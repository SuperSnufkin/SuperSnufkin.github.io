pluginManagement { repositories { maven("https://dl.google.com/dl/android/maven2"); maven("https://maven-central.storage-download.googleapis.com/maven2"); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { maven("https://dl.google.com/dl/android/maven2"); maven("https://maven-central.storage-download.googleapis.com/maven2"); mavenCentral() } }
rootProject.name = "PachiMicroOS"
include(":app")
