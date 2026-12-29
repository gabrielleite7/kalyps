fn main() {
    // o dashboard é embutido no binário: recompilar quando ele mudar
    println!("cargo:rerun-if-changed=../../dashboard/dist");
    tauri_build::build()
}
