package com.astrolaabh.intelligence.feature.report

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.PersistableBundle
import androidx.core.content.FileProvider
import com.astrolaabh.intelligence.MainActivity
import com.astrolaabh.intelligence.core.net.Failure
import java.io.File

private fun Context.link(file: File) = FileProvider.getUriForFile(this, "$packageName.files", file)

/** Opens the phone's own share list. This app is left out: it takes files in, so Android would offer it for its own reports too. */
private fun Context.offer(send: Intent, title: String) = startActivity(
    Intent.createChooser(send, title).putExtra(Intent.EXTRA_EXCLUDE_COMPONENTS, arrayOf(ComponentName(this, MainActivity::class.java))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
)

/** The person using the app decides where the file goes. */
fun shareFile(context: Context, file: File, type: String, title: String) {
    val send = Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, context.link(file)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    send.clipData = ClipData.newRawUri(null, context.link(file))
    context.offer(send, title)
}

fun openFile(context: Context, file: File, type: String) {
    try {
        context.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(context.link(file), type).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK))
    } catch (e: ActivityNotFoundException) {
        throw Failure("no_app", "No app on this phone can open this file. Share it instead.", cause = e)
    }
}

fun shareText(context: Context, text: String, title: String) {
    context.offer(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), title)
}

fun copyText(context: Context, text: String, label: String = "Customer summary") {
    val clip = ClipData.newPlainText(label, text)
    if (Build.VERSION.SDK_INT >= 33) clip.description.extras = PersistableBundle().apply { putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true) }
    context.getSystemService(ClipboardManager::class.java).setPrimaryClip(clip)
}

/** A readable file name without characters that some apps refuse. */
fun fileName(title: String, ending: String) = title.replace(Regex("[^\\p{L}\\p{M}\\p{N} ._-]+"), " ").replace(Regex("\\s+"), " ").trim().take(80).ifEmpty { "Report" } + ending
