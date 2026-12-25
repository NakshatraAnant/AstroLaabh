package com.astrolaabh.intelligence.core.work

import android.content.Context
import android.net.Uri
import android.util.Log
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.astrolaabh.intelligence.AstroApp
import com.astrolaabh.intelligence.core.net.Api
import com.astrolaabh.intelligence.core.net.Created
import com.astrolaabh.intelligence.core.net.DocumentAdded
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.JSON_TYPE
import com.astrolaabh.intelligence.core.net.json
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.UUID
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.RequestBody.Companion.toRequestBody

/** A file chosen on the phone, before anything is sent. */
data class Picked(val uri: Uri, val name: String, val size: Long)

@Serializable data class PendingFile(val name: String, val size: Long, val uploadId: String? = null, val sent: Long = 0)

/** One upload. It is kept on disk until the server has everything, so it continues after the app or the phone restarts. */
@Serializable data class Pending(
    val id: String, val title: String, val target: String, val request: JsonObject, val files: List<PendingFile>, val status: String = WAITING, val message: String? = null, val code: String? = null,
    /** The conversation or document that was created, or the earlier one with the same file. */
    val result: String? = null,
) {
    val total get() = files.sumOf { it.size }
    val sent get() = files.sumOf { it.sent }
    val share get() = if (total == 0L) 0f else sent.toFloat() / total
    val open get() = status == WAITING || status == SENDING

    companion object {
        const val WAITING = "waiting"
        const val SENDING = "sending"
        const val DONE = "done"
        const val FAILED = "failed"
        const val CONVERSATION = "conversations"
        const val DOCUMENT = "knowledge/documents"
    }
}

/** Copies chosen files into private storage and sends them in parts, also while the app is in the background. */
class Uploads(private val context: Context, private val enqueue: (String, Boolean) -> Unit = { id, replace -> schedule(context, id, replace) }) {
    private val folder = File(context.filesDir, "uploads")
    private val state = MutableStateFlow(folder.listFiles().orEmpty().mapNotNull { dir -> runCatching { json.decodeFromString<Pending>(File(dir, "upload.json").readText()) }.getOrNull() }.sortedByDescending { it.id })
    val all: StateFlow<List<Pending>> = state.asStateFlow()

    fun find(id: String): Pending? = state.value.firstOrNull { it.id == id }
    fun file(id: String, number: Int) = File(File(folder, id), "$number.part")

    fun describe(uri: Uri): Picked {
        var name: String? = null
        var size = -1L
        try {
            context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    name = c.getColumnIndex(OpenableColumns.DISPLAY_NAME).takeIf { it >= 0 }?.let(c::getString)
                    size = c.getColumnIndex(OpenableColumns.SIZE).takeIf { it >= 0 && !c.isNull(it) }?.let(c::getLong) ?: -1L
                }
            }
        } catch (_: Exception) {
            // Some apps do not describe their files. The end of the address is shown instead.
        }
        val ending = context.contentResolver.getType(uri)?.let(MimeTypeMap.getSingleton()::getExtensionFromMimeType)
        val shown = name ?: uri.lastPathSegment?.substringAfterLast('/') ?: "File"
        return Picked(uri, if ('.' in shown || ending == null) shown else "$shown.$ending", size)
    }

    suspend fun start(title: String, target: String, request: JsonObject, picked: List<Picked>): String = withContext(Dispatchers.IO) {
        val id = "%013d-%s".format(System.currentTimeMillis(), UUID.randomUUID().toString().take(8))
        val dir = File(folder, id).apply { mkdirs() }
        try {
            val files = picked.mapIndexed { n, p ->
                val copy = File(dir, "$n.part")
                (context.contentResolver.openInputStream(p.uri) ?: throw IOException("no stream")).use { from -> copy.outputStream().use { from.copyTo(it, 256 * 1024) } }
                if (copy.length() == 0L) throw Failure("empty_file", "“${p.name}” is empty.")
                PendingFile(p.name, copy.length())
            }
            val pending = Pending(id, title, target, request, files)
            write(pending)
            state.update { listOf(pending) + it }
            enqueue(id, false)
            id
        } catch (e: Failure) {
            dir.deleteRecursively()
            throw e
        } catch (e: IOException) {
            dir.deleteRecursively()
            throw Failure("unreadable", "A chosen file could not be read. Check the free space on this phone and choose the file again.", cause = e)
        } catch (e: SecurityException) {
            dir.deleteRecursively()
            throw Failure("unreadable", "This app may no longer open the chosen file. Choose it again.", cause = e)
        }
    }

    fun change(id: String, change: (Pending) -> Pending) {
        state.update { list -> list.map { if (it.id == id) change(it) else it } }
        find(id)?.let(::write)
    }

    /** Starts what was not finished. Android keeps this work itself, but it can lose it, for example when it ends the app. */
    fun resume() = state.value.filter { it.open }.forEach { enqueue(it.id, false) }

    fun retry(id: String, extra: Pair<String, Boolean>? = null) {
        change(id) { it.copy(status = Pending.WAITING, message = null, code = null, result = null, request = if (extra == null) it.request else JsonObject(it.request + (extra.first to JsonPrimitive(extra.second)))) }
        enqueue(id, true)
    }

    /** Stops the upload and removes the copies on this phone. */
    fun remove(id: String) {
        WorkManager.getInstance(context).cancelUniqueWork(name(id))
        state.update { list -> list.filterNot { it.id == id } }
        File(folder, id).deleteRecursively()
    }

    fun removeAll() = state.value.forEach { remove(it.id) }

    /** The copies are no longer needed once the server has them. */
    fun finish(id: String, result: String) {
        change(id) { it.copy(status = Pending.DONE, result = result, message = null, code = null) }
        find(id)?.files?.indices?.forEach { file(id, it).delete() }
    }

    private fun write(p: Pending) {
        val dir = File(folder, p.id)
        if (!dir.isDirectory) return
        val next = File(dir, "upload.json.new")
        next.writeText(json.encodeToString(p))
        Files.move(next.toPath(), File(dir, "upload.json").toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE) // never half written
    }

    companion object {
        fun name(id: String) = "upload-$id"

        private fun schedule(context: Context, id: String, replace: Boolean) {
            val work = OneTimeWorkRequestBuilder<UploadWorker>().setInputData(workDataOf("id" to id)).setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 10, TimeUnit.SECONDS).build()
            WorkManager.getInstance(context).enqueueUniqueWork(name(id), if (replace) ExistingWorkPolicy.REPLACE else ExistingWorkPolicy.KEEP, work)
        }
    }
}

/** Sends one upload. Parts the server already has are not sent again. */
class Sender(private val api: Api, private val uploads: Uploads) {
    /** True when finished or failed for good, false when it should be tried again later. */
    suspend fun send(id: String): Boolean {
        val job = uploads.find(id) ?: return true
        if (!job.open) return true
        return try {
            uploads.change(id) { it.copy(status = Pending.SENDING, message = null) }
            val ids = job.files.indices.map { sendFile(id, it) }
            uploads.finish(id, create(job, ids))
            api.changed()
            true
        } catch (e: CancellationException) { // Android stopped this work, for example because the phone changed its network, and starts it again by itself
            uploads.change(id) { if (it.open) it.copy(status = Pending.WAITING, message = null) else it }
            throw e
        } catch (e: Failure) {
            if (e.temporary || e.status == 429) {
                uploads.change(id) { it.copy(status = Pending.WAITING, message = e.message) }
                false
            } else {
                val earlier = runCatching { e.details?.jsonObject?.get("conversation_id")?.jsonPrimitive?.content }.getOrNull()
                uploads.change(id) { it.copy(status = Pending.FAILED, message = e.message, code = e.code, result = earlier) }
                true
            }
        } catch (e: Exception) { // never leaves an upload that seems to go on for ever. The log names the kind of problem only, because a message could hold what customers wrote
            Log.w("AstroLaabh", "an upload stopped: ${generateSequence<Throwable>(e) { it.cause }.take(5).joinToString(" < ") { "${it.javaClass.name} at ${it.stackTrace.firstOrNull()}" }}")
            uploads.change(id) { it.copy(status = Pending.FAILED, message = "The upload stopped because of a problem in this app. Nothing is lost. Try again.", code = "app_problem") }
            true
        }
    }

    private suspend fun sendFile(id: String, number: Int): String {
        val info = uploads.find(id)?.files?.getOrNull(number) ?: throw Failure("cancelled", "This upload was cancelled.")
        val source = uploads.file(id, number)
        if (source.length() != info.size) throw Failure("unreadable", "The copy of “${info.name}” is no longer complete. Choose the file again.")
        fun note(uploadId: String, sent: Long) = uploads.change(id) { p -> p.copy(files = p.files.mapIndexed { n, f -> if (n == number) f.copy(uploadId = uploadId, sent = sent) else f }) }
        var state = info.uploadId?.let { known ->
            try {
                api.uploadState(known)
            } catch (e: Failure) {
                if (e.status == 404) null else throw e // the server removes unfinished uploads after a day
            }
        } ?: api.startUpload(info.name, info.size)
        note(state.id, state.received)
        withContext(Dispatchers.IO) {
            source.inputStream().use { input ->
                val part = ByteArray(state.partSize)
                input.skipNBytesCompat(state.received)
                while (state.received < info.size) {
                    val count = input.fill(part)
                    if (count <= 0) throw Failure("unreadable", "“${info.name}” could not be read to the end.")
                    val offset = state.received
                    state = api.sendPart(state.id, offset, part, count)
                    if (state.received != offset + count) input.channel.position(state.received)
                    note(state.id, state.received)
                }
            }
        }
        return state.id
    }

    private suspend fun create(job: Pending, ids: List<String>): String {
        val key = if (job.target == Pending.DOCUMENT) "upload_id" to JsonPrimitive(ids.first()) else "upload_ids" to JsonArray(ids.map(::JsonPrimitive))
        val content = JsonObject(job.request + key).toString().toRequestBody(JSON_TYPE)
        return api.http.call("POST", job.target, body = content) {
            val text = it.body.string()
            if (job.target == Pending.DOCUMENT) json.decodeFromString<DocumentAdded>(text).version.id else json.decodeFromString<Created>(text).conversation.id
        }
    }

    private fun java.io.FileInputStream.skipNBytesCompat(count: Long) { channel.position(count) }

    private fun java.io.InputStream.fill(target: ByteArray): Int {
        var n = 0
        while (n < target.size) {
            val r = read(target, n, target.size - n)
            if (r < 0) break
            n += r
        }
        return n
    }
}

class UploadWorker(context: Context, parameters: WorkerParameters) : CoroutineWorker(context, parameters) {
    override suspend fun doWork(): Result {
        val parts = (applicationContext as AstroApp).parts
        val id = inputData.getString("id") ?: return Result.failure()
        return if (parts.sender.send(id)) Result.success() else Result.retry()
    }
}
