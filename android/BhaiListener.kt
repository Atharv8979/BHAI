// Add your package line and let Android Studio resolve the imports.
// Set PC_IP to your PC's IPv4 address and TOKEN to the same BHAI_PHONE_TOKEN.

private const val PC_IP = "192.168.1.10"
private const val TOKEN = "CHANGE_ME_TO_A_LONG_RANDOM_TOKEN"
private const val BASE_URL = "http://$PC_IP:8765"

class BhaiListener : NotificationListenerService() {
    private val prefs by lazy { getSharedPreferences("bhai", Context.MODE_PRIVATE) }

    private fun postJson(path: String, body: JSONObject) {
        thread {
            try {
                val c = URL(BASE_URL + path).openConnection() as HttpURLConnection
                c.requestMethod = "POST"
                c.setRequestProperty("Content-Type", "application/json")
                c.setRequestProperty("X-Token", TOKEN)
                c.connectTimeout = 3000
                c.readTimeout = 3000
                c.doOutput = true
                c.outputStream.use { it.write(body.toString().toByteArray()) }
                c.responseCode
                c.disconnect()
            } catch (e: Exception) {
                Log.w("BHAI", e.toString())
            }
        }
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val pkg = sbn.packageName ?: return
        // never forward banking, OTP or messaging apps
        if (pkg.contains("bank") || pkg.contains("upi") || pkg.contains("otp") ||
            pkg.contains("sms") || pkg.contains("whatsapp") || pkg.contains("telegram")) return
        val title = sbn.notification.extras.getCharSequence("android.title")?.toString() ?: return
        if (prefs.getBoolean("paused", false)) return
        postJson("/phone", JSONObject().put("kind", "notification").put("title", "$pkg: $title"))
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForeground(1, notification())
        pollCallCommands()
        reportHealth()
        return START_STICKY
    }

    private fun notification(): Notification {
        val channel = NotificationChannel("bhai", "B.H.A.I. link", NotificationManager.IMPORTANCE_MIN)
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        return Notification.Builder(this, "bhai").setContentTitle("B.H.A.I. connected").build()
    }

    private fun pollCallCommands() {
        thread {
            while (true) {
                try {
                    val c = URL("$BASE_URL/call").openConnection() as HttpURLConnection
                    c.setRequestProperty("X-Token", TOKEN)
                    val text = c.inputStream.bufferedReader().use { it.readText() }
                    val cmd = JSONObject(text).optJSONObject("command")
                    if (cmd != null) {
                        val number = cmd.optString("number")
                        if (number.isNotEmpty() &&
                            ContextCompat.checkSelfPermission(this, Manifest.permission.CALL_PHONE)
                            == PackageManager.PERMISSION_GRANTED) {
                            startActivity(Intent(Intent.ACTION_CALL, Uri.parse("tel:$number"))
                                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                        }
                    }
                    c.disconnect()
                } catch (e: Exception) {
                    Log.w("BHAI", e.toString())
                }
                Thread.sleep(5000)
            }
        }
    }

    private fun reportHealth() {
        thread {
            try {
                val bm = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
                val battery = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                val stat = StatFs(Environment.getDataDirectory().path)
                val freeGb = stat.availableBytes / 1_000_000_000.0
                postJson("/phone", JSONObject()
                    .put("kind", "phone_health")
                    .put("title", "Battery $battery%, storage ${"%.1f".format(freeGb)} GB free")
                    .put("battery", battery)
                    .put("storage_gb", freeGb))
            } catch (e: Exception) {
                Log.w("BHAI", e.toString())
            }
        }
    }
}

class PhoneStateReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        if (intent.action != TelephonyManager.ACTION_PHONE_STATE_CHANGED) return
        val state = intent.getStringExtra(TelephonyManager.EXTRA_STATE)
        if (state == TelephonyManager.EXTRA_STATE_RINGING) {
            val number = intent.getStringExtra(TelephonyManager.EXTRA_INCOMING_NUMBER) ?: "Unknown"
            BhaiListener().postJson("/phone",
                JSONObject().put("kind", "missed_call").put("title", "Incoming call: $number"))
        }
    }
}

class MainActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = getSharedPreferences("bhai", Context.MODE_PRIVATE)
        val toggle = Switch(this).apply { isChecked = !prefs.getBoolean("paused", false) }
        toggle.setOnCheckedChangeListener { _, on -> prefs.edit().putBoolean("paused", !on).apply() }
        setContentView(toggle)
    }
}
