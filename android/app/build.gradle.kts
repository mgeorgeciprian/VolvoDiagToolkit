// Android wrapper for the Volvo Diagnostic Toolkit.
// The Python package (../../python) runs unchanged inside the app through
// Chaquopy; the dashboard it serves on 127.0.0.1 is shown in a WebView, and a
// small Bluetooth-SPP <-> TCP bridge lets the ELM327 transport reach the adapter.
plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

android {
    namespace = "io.github.volvodiag"
    compileSdk = 34

    defaultConfig {
        applicationId = "io.github.volvodiag"
        minSdk = 24
        targetSdk = 34
        versionCode = 12
        versionName = "0.8.0"
        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    // The YAML parameter databases ship as APK assets (copied to app storage on
    // first start), generated from the repository's definitions/ directory.
    sourceSets["main"].assets.srcDir(layout.buildDirectory.dir("generated/defassets"))
}

val syncDefinitions by tasks.registering(Sync::class) {
    from("../../definitions")
    into(layout.buildDirectory.dir("generated/defassets/definitions"))
}
tasks.named("preBuild") { dependsOn(syncDefinitions) }

chaquopy {
    defaultConfig {
        version = "3.11"
        pip {
            install("PyYAML")
            install("pyserial")
        }
    }
    sourceSets {
        getByName("main") {
            srcDir("../../python")   // the volvo_diag package itself
        }
    }
}
