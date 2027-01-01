class BhaiListener : NotificationListenerService() {
    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val title = sbn.notification.extras.getCharSequence("android.title") ?: return
        val body = JSONObject().put("kind", "notification").put("title", title.toString())
        thread {
            try {
                val c = URL("http://PC_IP:8765/phone").openConnection() as HttpURLConnection
                c.requestMethod = "POST"
                c.setRequestProperty("Content-Type", "application/json")
                c.setRequestProperty("X-Token", "SAME_TOKEN_AS_PC")
                c.doOutput = true
                c.outputStream.use { it.write(body.toString().toByteArray()) }
                c.responseCode
                c.disconnect()
            } catch (e: Exception) { Log.w("BHAI", e.toString()) }
        }
    }
}
