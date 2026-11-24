pluginManagement {
    repositories {
        maven { name = "AliyunGoogleMirror"; url = uri("https://maven.aliyun.com/repository/google") }
        google()
        mavenCentral()
        gradlePluginPortal()
    }
    // Resolve Android Gradle Plugin from its published module directly. Some network mirrors do
    // not expose Google's plugin marker artifact even though the Android plugin itself is present.
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.android.application") {
                useModule("com.android.tools.build:gradle:${requested.version}")
            }
        }
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven { name = "AliyunGoogleMirror"; url = uri("https://maven.aliyun.com/repository/google") }
        google()
        mavenCentral()
    }
}
rootProject.name = "Saturn Browser"
include(":app")
