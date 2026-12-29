# KALYPS — integração com o ZSH. Reversível: 'kalyps uninstall' remove a linha do ~/.zshrc.
# Usa só hooks oficiais (add-zsh-hook). Não registra teclas e não lê a saída dos comandos.
[[ -o interactive && -z $KALYPS_PRIVATE && -z $_KALYPS_LOADED ]] || return 0
zmodload zsh/net/socket zsh/system zsh/datetime zsh/mathfunc 2>/dev/null || return 0
autoload -Uz add-zsh-hook

typeset -g _KALYPS_LOADED=1
typeset -g _KALYPS_RUN=${KALYPS_RUNTIME:-${XDG_RUNTIME_DIR:+$XDG_RUNTIME_DIR/kalyps}}
[[ -n $_KALYPS_RUN ]] || _KALYPS_RUN=${XDG_DATA_HOME:-$HOME/.local/share}/kalyps/run
typeset -gx KALYPS_SID="$$-$RANDOM$RANDOM"
typeset -g _KALYPS_CMD= _KALYPS_CWD=
typeset -gF _KALYPS_T0=0
typeset -ga _KALYPS_QUEUE

_kalyps_preexec() {
  # Sem sessão ativa o arquivo não existe e nada é guardado, nem em memória.
  [[ -e $_KALYPS_RUN/observing ]] || { _KALYPS_CMD=; return 0 }
  _KALYPS_CMD=$1 _KALYPS_CWD=$PWD _KALYPS_T0=$EPOCHREALTIME
}

_kalyps_precmd() {
  local st=$? ps="$pipestatus"
  [[ -n $_KALYPS_CMD ]] || return 0
  emulate -L zsh
  local cmd=${_KALYPS_CMD[1,16000]} REPLY
  _KALYPS_CMD=
  [[ -e $_KALYPS_RUN/observing && $cmd != ' '* ]] || return 0
  local -a f
  # outro hook pode ter alterado pipestatus; só vale se o último for coerente com a saída
  [[ ${ps##* } == $st ]] || ps=$st
  f=(E "$KALYPS_SID" "$_KALYPS_T0" "$(( int((EPOCHREALTIME - _KALYPS_T0) * 1000) ))" "$st" "$ps" "$_KALYPS_CWD" "$cmd")
  f=("${(@)f//[$'\x1e\x1f']/ }")
  # fila limitada, só em memória: o comando bruto nunca vai para o disco
  _KALYPS_QUEUE+=("${(pj:\x1f:)f}"$'\x1e')
  (( $#_KALYPS_QUEUE > 50 )) && _KALYPS_QUEUE=("${(@)_KALYPS_QUEUE[-50,-1]}")
  if zsocket $_KALYPS_RUN/observer.sock 2>/dev/null; then
    local -i fd=$REPLY
    syswrite -o $fd -- "${(j::)_KALYPS_QUEUE}" 2>/dev/null && _KALYPS_QUEUE=()
    exec {fd}>&-
  fi
  return 0
}

add-zsh-hook preexec _kalyps_preexec
add-zsh-hook precmd _kalyps_precmd

# 'ajuda' só é definida se o nome estiver livre; 'kalyps ajuda' funciona sempre.
if ! (( $+functions[ajuda] || $+aliases[ajuda] || $+commands[ajuda] )); then
  function ajuda { kalyps ajuda "$@" }   # 'function' evita a expansão de alias
fi

# --- ghost text ----------------------------------------------------------------------------
_kalyps_ask() {   # $1 linha; resposta em REPLY
  emulate -L zsh
  local fd chunk buf= line=${1//[$'\x1e\x1f']/ }
  REPLY=
  zsocket $_KALYPS_RUN/observer.sock 2>/dev/null || return 1
  fd=$REPLY REPLY=
  syswrite -o $fd -- "S"$'\x1f'"$PWD"$'\x1f'"$line"$'\x1e' 2>/dev/null
  # limite curto: se o serviço atrasar, a digitação segue sem sugestão
  while [[ $buf != *$'\x1e' ]] && sysread -i $fd -t 0.06 chunk 2>/dev/null; do buf+=$chunk; done
  exec {fd}>&-
  [[ $buf == G$'\x1f'*$'\x1e' ]] || return 1
  REPLY=${${buf#G$'\x1f'}%$'\x1e'}
}

if [[ -n $_TIA_LOADED || $KALYPS_GHOST == 0 || ! -o zle ]]; then
  :   # o terminal-ai (ou o usuário) já cuida das sugestões e da tecla TAB
elif (( $+functions[_zsh_autosuggest_start] )); then
  # reaproveita o zsh-autosuggestions: ele desenha e consulta de forma assíncrona
  _zsh_autosuggest_strategy_kalyps() {
    local REPLY
    _kalyps_ask "$1" && [[ -n $REPLY ]] && typeset -g suggestion="$1$REPLY"
  }
  ZSH_AUTOSUGGEST_STRATEGY=(${ZSH_AUTOSUGGEST_STRATEGY:-history} kalyps)
  ZSH_AUTOSUGGEST_USE_ASYNC=1
  typeset -g _KALYPS_TAB=${${(z)"$(bindkey '^I')"}[-1]}
  _kalyps_tab() {
    if [[ -n $POSTDISPLAY ]] && (( CURSOR == $#BUFFER )); then zle autosuggest-accept; else zle ${_KALYPS_TAB:-expand-or-complete}; fi
  }
  _kalyps_dismiss() { zle autosuggest-clear }
  zle -N _kalyps_tab; zle -N _kalyps_dismiss
  bindkey '^I' _kalyps_tab
  [[ "$(bindkey -lL main)" == *(viins|vicmd)* ]] || bindkey '^[' _kalyps_dismiss
else
  autoload -Uz add-zle-hook-widget
  typeset -g _KALYPS_LAST= _KALYPS_OFF= _KALYPS_TAB=${${(z)"$(bindkey '^I')"}[-1]}
  _kalyps_draw() {
    region_highlight=("${(@)region_highlight:#*memo=kalyps*}")
    POSTDISPLAY=$1
    [[ -n $1 ]] && region_highlight+=("$#BUFFER $(( $#BUFFER + $#1 )) fg=244 memo=kalyps")
    return 0
  }
  _kalyps_redraw() {
    [[ $CONTEXT == start && $BUFFER != "$_KALYPS_LAST" ]] || return 0
    (( PENDING || KEYS_QUEUED_COUNT )) && return 0    # ainda há teclas chegando: espera
    _KALYPS_LAST=$BUFFER
    local REPLY=
    (( CURSOR == $#BUFFER && $#BUFFER > 1 )) && _kalyps_ask "$BUFFER"
    _kalyps_draw "$REPLY"
  }
  _kalyps_accept() {
    if [[ -n $POSTDISPLAY ]] && (( CURSOR == $#BUFFER )); then
      BUFFER+=$POSTDISPLAY CURSOR=$#BUFFER; _KALYPS_LAST=$BUFFER; _kalyps_draw ""
    else zle ${_KALYPS_TAB:-expand-or-complete}; fi
  }
  _kalyps_accept_word() {
    setopt localoptions extendedglob
    if [[ -n $POSTDISPLAY ]] && (( CURSOR == $#BUFFER )); then
      local part=${(M)POSTDISPLAY##[[:space:]]#[^[:space:]]##} rest
      rest=${POSTDISPLAY#"$part"}
      BUFFER+=$part CURSOR=$#BUFFER; _KALYPS_LAST=$BUFFER; _kalyps_draw "$rest"
    else zle forward-word; fi
  }
  _kalyps_dismiss() { _KALYPS_LAST=$BUFFER; _kalyps_draw "" }
  _kalyps_finish() { _KALYPS_LAST=; _kalyps_draw "" }
  zle -N _kalyps_accept; zle -N _kalyps_accept_word; zle -N _kalyps_dismiss
  bindkey '^I' _kalyps_accept
  bindkey "${KALYPS_KEY_WORD:-^[[1;5C}" _kalyps_accept_word
  [[ "$(bindkey -lL main)" == *(viins|vicmd)* ]] || bindkey '^[' _kalyps_dismiss
  add-zle-hook-widget line-pre-redraw _kalyps_redraw
  add-zle-hook-widget line-finish _kalyps_finish
fi
return 0
