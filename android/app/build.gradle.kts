import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// Signing details stay outside the repository. See docs/DEPLOYMENT_GUIDE.md.
val signing = Properties().apply {
    val file = rootProject.file(providers.gradleProperty("astro.signing").getOrElse("../.runtime/android-signing.properties"))
    if (file.isFile) file.inputStream().use(::load)
}

android {
    namespace = "com.astrolaabh.intelligence"
    compileSdk { version = release(37) { minorApiLevel = 1 } }
    buildToolsVersion = "37.0.0"

    defaultConfig {
        applicationId = "com.astrolaabh.intelligence"
        minSdk = 26
        targetSdk = 36 // From 37 on, reaching a server in the same Wi-Fi needs an extra permission dialog (ACCESS_LOCAL_NETWORK)
        versionCode = 1
        versionName = "1.0.0"
        // Shown as the suggested server on first start. It can be changed in the app; it holds no secret.
        buildConfigField("String", "DEFAULT_SERVER", "\"${providers.gradleProperty("astro.server").getOrElse("")}\"")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    signingConfigs {
        if (signing.containsKey("storeFile")) create("release") {
            storeFile = rootProject.file(signing.getProperty("storeFile"))
            storePassword = signing.getProperty("storePassword")
            keyAlias = signing.getProperty("keyAlias")
            keyPassword = signing.getProperty("keyPassword")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("release")
        }
        debug { applicationIdSuffix = ".debug" }
    }
    buildFeatures { compose = true; buildConfig = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    packaging { resources.excludes += setOf("/META-INF/{AL2.0,LGPL2.1}", "/META-INF/versions/9/OSGI-INF/**") }
    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all {
                it.maxHeapSize = "1200m"
                it.systemProperty("robolectric.graphicsMode", "NATIVE")
                it.testLogging { events("failed", "skipped"); exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL }
            }
        }
    }
    lint {
        abortOnError = true
        checkReleaseBuilds = false // done in a step of its own, see .github/workflows/checks.yml
        disable += "ModifierParameter" // the order of parameters is chosen for short calls
        disable += "OldTargetApi" // see targetSdk above
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.androidx.core)
    implementation(libs.androidx.splash)
    implementation(libs.androidx.activity)
    implementation(libs.androidx.navigation)
    implementation(libs.androidx.lifecycle.viewmodel)
    implementation(libs.androidx.lifecycle.runtime)
    implementation(libs.androidx.work)
    implementation(libs.androidx.datastore)
    implementation(libs.compose.ui)
    implementation(libs.compose.foundation)
    implementation(libs.compose.material3)
    implementation(libs.media3.exoplayer)
    implementation(libs.media3.okhttp)
    implementation(libs.okhttp)
    implementation(libs.serialization.json)
    implementation(libs.coroutines.android)

    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.okhttp.mockserver)
    testImplementation(libs.okhttp.tls)
    testImplementation(libs.coroutines.test)
    testImplementation(libs.compose.test)
    testImplementation(libs.androidx.work.testing)
    debugImplementation(libs.compose.test.manifest)
}
