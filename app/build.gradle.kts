plugins {
    id("com.android.application")
}

android {
    namespace = "com.swtime.deathstar"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.swtime.deathstar"
        minSdk = 34
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }
}
