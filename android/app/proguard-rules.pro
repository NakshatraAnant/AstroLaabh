# kotlinx.serialization ships its own rules. Crash reports keep readable line numbers.
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
# Optional TLS providers that OkHttp looks for but Android does not need
-dontwarn org.bouncycastle.jsse.**
-dontwarn org.conscrypt.**
-dontwarn org.openjsse.**
