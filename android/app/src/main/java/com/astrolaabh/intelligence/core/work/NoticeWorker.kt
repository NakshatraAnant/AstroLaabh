package com.astrolaabh.intelligence.core.work

import android.Manifest
import android.annotation.SuppressLint
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.edit
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.astrolaabh.intelligence.AstroApp
import com.astrolaabh.intelligence.MainActivity
import com.astrolaabh.intelligence.R
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Notice
import java.util.concurrent.TimeUnit

/** Asks the server for new notices about every 15 minutes. No outside push service is involved. */
class NoticeWorker(context: Context, parameters: WorkerParameters) : CoroutineWorker(context, parameters) {
    override suspend fun doWork(): Result {
        val parts = (applicationContext as AstroApp).parts
        if (parts.store.current.refresh == null || !parts.store.current.notify) return Result.success()
        return try {
            val seen = applicationContext.getSharedPreferences("notices", Context.MODE_PRIVATE)
            val last = seen.getString("last", null)
            val new = parts.api.unread().items.filter { last == null || (it.createdAt ?: "") > last }
            new.reversed().forEach { show(applicationContext, it) }
            new.mapNotNull { it.createdAt }.maxOrNull()?.let { seen.edit { putString("last", it) } }
            Result.success()
        } catch (e: Failure) {
            if (e.temporary) Result.retry() else Result.success()
        }
    }

    companion object {
        private const val NAME = "notices"

        fun start(context: Context) {
            val work = PeriodicWorkRequestBuilder<NoticeWorker>(15, TimeUnit.MINUTES).setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(NAME, ExistingPeriodicWorkPolicy.KEEP, work)
        }

        fun stop(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(NAME)
            NotificationManagerCompat.from(context).cancelAll()
        }

        fun allowed(context: Context) = Build.VERSION.SDK_INT < 33 || ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

        /** Names no customer and quotes no message, because a lock screen can be read by anyone. */
        @SuppressLint("MissingPermission")
        private fun show(context: Context, notice: Notice) {
            if (!allowed(context)) return
            context.getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel(NAME, "Updates", NotificationManager.IMPORTANCE_DEFAULT))
            val open = Intent(context, MainActivity::class.java).putExtra(MainActivity.NOTICE, notice.conversationId ?: "").setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
            val tap = PendingIntent.getActivity(context, notice.id.hashCode(), open, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            NotificationManagerCompat.from(context).notify(notice.id.hashCode(), NotificationCompat.Builder(context, NAME).setSmallIcon(R.drawable.ic_notice).setContentTitle(notice.title).setContentText("Open the app to see the details.").setContentIntent(tap).setAutoCancel(true).build())
        }
    }
}
