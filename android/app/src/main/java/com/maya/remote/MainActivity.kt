package com.maya.remote

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.pm.PackageManager
import android.content.Context
import android.content.Intent
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.PopupWindow
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import okhttp3.Call
import okhttp3.Callback
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString.Companion.toByteString
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.InetSocketAddress
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLSocket
import javax.net.ssl.TrustManager
import javax.net.ssl.X509TrustManager

/**
 * Maya_Assistant — native Android remote companion.
 *
 * Talks to the existing desktop dashboard API while preserving pairing,
 * TLS certificate pinning, WebSocket chat, and file upload logic.
 */
class MainActivity : Activity() {

    private val prefs by lazy { getSharedPreferences("maya_assistance", MODE_PRIVATE) }
    private val defaultClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(12, TimeUnit.SECONDS)
            .readTimeout(35, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    private var baseUrl = ""
    private var activeClient: OkHttpClient? = null
    private var token = ""
    private var deviceToken = ""
    private var chatSocket: WebSocket? = null
    private var audioSocket: WebSocket? = null
    private var audioRecord: AudioRecord? = null
    private var audioThread: Thread? = null
    private val micStreaming = AtomicBoolean(false)
    private var micStartMs = 0L
    private var micTimerRunnable: Runnable? = null
    private var speechRecognizer: SpeechRecognizer? = null
    private var sttListening = false
    private var sttLastText = ""
    private val mainHandler = Handler(Looper.getMainLooper())
    private var reconnectAttempt = 0
    private var reconnectRunnable: Runnable? = null
    private var activityStarted = false
    @Volatile private var maxCommandLength = DEFAULT_MAX_COMMAND_LENGTH

    private lateinit var root: LinearLayout
    private lateinit var statusText: TextView
    private lateinit var statusDot: View
    private lateinit var heroCard: LinearLayout
    private lateinit var connectCard: LinearLayout
    private lateinit var conversationCard: LinearLayout
    private lateinit var serverInput: EditText
    private lateinit var chatScroll: ScrollView
    private lateinit var chatColumn: LinearLayout
    private lateinit var messageInput: EditText
    private lateinit var micButton: IconView
    private lateinit var attachButton: View
    private lateinit var chipsRow: HorizontalScrollView
    private lateinit var chatPage: LinearLayout
    private lateinit var settingsPage: ScrollView
    private lateinit var navBar: LinearLayout
    private lateinit var navChat: NavItem
    private lateinit var navSettings: NavItem
    private lateinit var settingsStatus: TextView
    private lateinit var settingsAddress: TextView

    private var onChatTab = true

    private val pickFilesRequest = 1201
    private val recordAudioRequest = 1202
    private val speechIntentRequest = 1203

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = C_BG
        window.navigationBarColor = C_BG
        window.decorView.systemUiVisibility = 0
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)

        buildNativeInterface()

        if (intent.data != null) {
            handleIncomingIntent(intent)
        } else {
            restorePairedDevice()
        }
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        intent?.let { handleIncomingIntent(it) }
    }

    // --------------------------------------------------------------------- UI

    private fun buildNativeInterface() {
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(C_BG)
        }

        // ---- App header: avatar badge + live status dot, title, status line, overflow menu
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), dp(10), dp(8), dp(10))
        }

        val avatarBox = FrameLayout(this)
        val mark = ImageView(this).apply {
            setImageResource(R.mipmap.ic_launcher)
            scaleType = ImageView.ScaleType.CENTER_INSIDE
            setPadding(dp(3), dp(3), dp(3), dp(3))
            background = rounded(Color.WHITE, 12, Color.WHITE)
            clipToOutline = true
            contentDescription = "Maya_Assistant logo"
        }
        avatarBox.addView(mark, FrameLayout.LayoutParams(dp(40), dp(40)))
        statusDot = View(this).apply { background = statusDotDrawable(C_GOLD) }
        avatarBox.addView(
            statusDot,
            FrameLayout.LayoutParams(dp(14), dp(14), Gravity.BOTTOM or Gravity.END)
        )
        header.addView(avatarBox, LinearLayout.LayoutParams(dp(44), dp(44)))

        val brandBlock = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), 0, dp(8), 0)
            setOnClickListener { reconnectNow() }
        }
        brandBlock.addView(text("Maya_Assistant", 16f, C_TEXT, true).apply {
            setSingleLine(true)
            ellipsize = TextUtils.TruncateAt.END
        })
        statusText = text("Offline", 11f, C_GOLD, false).apply {
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            setSingleLine(true)
            ellipsize = TextUtils.TruncateAt.END
        }
        brandBlock.addView(statusText)
        header.addView(brandBlock, LinearLayout.LayoutParams(0, -2, 1f))

        val menuButton = IconView(this, Glyph.MORE, C_ICON, dp(10)).apply {
            contentDescription = "More options"
            setOnClickListener { showHeaderMenu(this) }
        }
        header.addView(menuButton, LinearLayout.LayoutParams(dp(40), dp(40)))
        root.addView(header)
        root.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))

        // ---- Pages (Chat / Settings)
        val pages = FrameLayout(this)

        chatPage = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(10))
        }

        // Hero greeting card (visible before pairing)
        heroCard = card()
        heroCard.addView(text("Hi, I'm Maya", 22f, C_TEXT, true))
        heroCard.addView(
            text(
                "Pair your phone with your PC to chat and share files.",
                12f,
                C_SUBTLE,
                false
            ).apply { setPadding(0, dp(4), 0, 0) }
        )
        chatPage.addView(heroCard, marginBottom(12))

        // PC pairing card (visible before pairing)
        connectCard = card()
        connectCard.addView(sectionTitle("CONNECT YOUR COMPUTER", "Pair Maya with the desktop assistant"))
        connectCard.addView(
            text(
                "Scan the QR code shown by Remote Control on your PC. The pairing link should open Maya automatically. You can also paste the full pairing URL here.",
                12f,
                C_SUBTLE,
                false
            ).apply { setPadding(0, dp(10), 0, dp(10)) }
        )
        serverInput = EditText(this).apply {
            hint = "Paste mayaremote:// or pairing URL"
            setHintTextColor(C_MUTED)
            setTextColor(C_TEXT)
            textSize = 13f
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            setSingleLine(true)
            setPadding(dp(14), dp(11), dp(14), dp(11))
            background = rounded(C_INPUT, 12, C_BORDER)
        }
        connectCard.addView(serverInput, marginBottom(10))
        connectCard.addView(
            primaryButton("CONNECT", C_INDIGO) {
                val raw = serverInput.text.toString().trim()
                if (raw.isBlank()) toast("Paste the pairing URL first") else handlePairingInput(raw)
            },
            LinearLayout.LayoutParams(-1, dp(46))
        )
        chatPage.addView(connectCard, marginBottom(12))

        // Open conversation feed (expands once paired)
        conversationCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.TRANSPARENT)
        }
        chatScroll = ScrollView(this).apply {
            isFillViewport = true
            clipToPadding = false
            isVerticalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            setBackgroundColor(Color.TRANSPARENT)
        }
        chatColumn = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(2), 0, dp(8))
        }
        chatScroll.addView(chatColumn)
        conversationCard.addView(chatScroll, LinearLayout.LayoutParams(-1, 0, 1f))
        chatPage.addView(conversationCard, LinearLayout.LayoutParams(-1, 0, 1f).apply {
            bottomMargin = dp(8)
        })

        // Quick action chips (shown once paired)
        chipsRow = HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            visibility = View.GONE
        }
        val chipsInner = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun chipGap() = LinearLayout.LayoutParams(-2, -2).apply { rightMargin = dp(8) }
        chipsInner.addView(chip("Summarize my day", 0x1A6366F1, 0x4D6366F1, C_INDIGO_LIGHT), chipGap())
        chipsInner.addView(chip("Set a reminder", 0x1A14B8A6, 0x4D14B8A6, 0xFF5EEAD4.toInt()), chipGap())
        chipsInner.addView(chip("Write a quick note", 0xFF1B2030.toInt(), C_BORDER, 0xFFCBD5E1.toInt()), chipGap())
        chipsInner.addView(chip("Weather update", 0xFF1B2030.toInt(), C_BORDER, 0xFFCBD5E1.toInt()), chipGap())
        chipsRow.addView(chipsInner)
        chatPage.addView(chipsRow, marginBottom(8))

        // Composer: attach, multi-line prompt, gradient send button
        val composer = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.BOTTOM
            background = rounded(C_PANEL, 16, C_BORDER)
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }

        attachButton = IconView(this, Glyph.ATTACH, C_ICON, dp(9)).apply {
            contentDescription = "Attach files"
            setOnClickListener { chooseFiles() }
        }
        composer.addView(attachButton, LinearLayout.LayoutParams(dp(40), dp(40)))

        messageInput = EditText(this).apply {
            hint = "Ask Maya_Assistant anything..."
            setHintTextColor(C_MUTED)
            setTextColor(C_TEXT)
            textSize = 14f
            inputType = InputType.TYPE_CLASS_TEXT or
                    InputType.TYPE_TEXT_FLAG_MULTI_LINE or
                    InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            minLines = 1
            maxLines = 5
            minHeight = dp(40)
            gravity = Gravity.CENTER_VERTICAL
            background = null
            setPadding(dp(6), dp(6), dp(8), dp(6))
            setOnFocusChangeListener { _, focused ->
                composer.background = rounded(C_PANEL, 16, if (focused) C_INDIGO else C_BORDER)
                refreshComposerActionButton()
            }
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
                override fun afterTextChanged(s: Editable?) {
                    refreshComposerActionButton()
                }
            })
        }
        composer.addView(messageInput, LinearLayout.LayoutParams(0, -2, 1f))

        // Single WhatsApp-style action button: Mic when empty, Send when typing or recording
        micButton = IconView(this, Glyph.MIC, Color.WHITE, dp(9)).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(C_INDIGO, C_TEAL)
            ).apply { cornerRadius = dp(12).toFloat() }
            contentDescription = "Voice message"
            setOnClickListener { onComposerActionClick() }
        }
        composer.addView(micButton, LinearLayout.LayoutParams(dp(40), dp(40)))

        chatPage.addView(composer)
        pages.addView(chatPage, FrameLayout.LayoutParams(-1, -1))

        settingsPage = buildSettingsPage()
        settingsPage.visibility = View.GONE
        pages.addView(settingsPage, FrameLayout.LayoutParams(-1, -1))

        root.addView(pages, LinearLayout.LayoutParams(-1, 0, 1f))

        // ---- Bottom navigation: Chat / Settings
        navBar = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        navBar.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
        val navRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(dp(8), dp(8), dp(8), dp(8))
        }
        navChat = navItem(Glyph.CHAT, "Chat") { showTab(true) }
        navSettings = navItem(Glyph.GEAR, "Settings") { showTab(false) }
        navRow.addView(navChat.root, LinearLayout.LayoutParams(0, -2, 1f))
        navRow.addView(navSettings.root, LinearLayout.LayoutParams(0, -2, 1f))
        navBar.addView(navRow)
        root.addView(navBar)

        setContentView(root)
        showTab(true)

        root.setOnApplyWindowInsetsListener { view, insets ->
            view.setPadding(
                insets.systemWindowInsetLeft,
                insets.systemWindowInsetTop,
                insets.systemWindowInsetRight,
                insets.systemWindowInsetBottom
            )
            // Hide the tab bar while the keyboard is open so the chat keeps its space
            navBar.visibility = if (insets.systemWindowInsetBottom > dp(160)) View.GONE else View.VISIBLE
            insets
        }
        root.requestApplyInsets()

        addMessage("Maya", "Hi! I'm ready. Connect to your PC to start our session.")
    }

    private fun buildSettingsPage(): ScrollView {
        val page = ScrollView(this).apply {
            isVerticalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
        }
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }

        content.addView(text("Settings", 22f, C_TEXT, true))
        content.addView(text("PERSONAL AI COMPANION", 9f, C_TEAL, true).apply {
            setPadding(0, dp(2), 0, dp(14))
            letterSpacing = 0.08f
        })

        val connection = card()
        connection.addView(sectionTitle("CONNECTION", "Your computer"))
        settingsStatus = text("Offline", 13f, C_GOLD, false).apply { setPadding(0, dp(12), 0, 0) }
        settingsAddress = text("Not paired", 12f, C_SUBTLE, false).apply { setPadding(0, dp(4), 0, dp(14)) }
        connection.addView(settingsStatus)
        connection.addView(settingsAddress)
        connection.addView(
            primaryButton("RECONNECT", C_INDIGO) { reconnectNow() },
            marginBottom(10).apply { height = dp(46) }
        )
        connection.addView(
            outlineButton("PAIR A NEW COMPUTER", C_TEXT) {
                showConnectionUi()
                showTab(true)
            },
            marginBottom(10).apply { height = dp(46) }
        )
        connection.addView(
            outlineButton("FORGET THIS DEVICE", C_GOLD) { forgetDevice() },
            LinearLayout.LayoutParams(-1, dp(46))
        )
        content.addView(connection, marginBottom(12))

        val about = card()
        about.addView(sectionTitle("ABOUT", "Maya_Assistant"))
        about.addView(
            text(
                "Chat with the Maya assistant running on your PC and send files straight from your phone. Your phone and PC must be on the same Wi-Fi network.",
                12f,
                C_SUBTLE,
                false
            ).apply { setPadding(0, dp(10), 0, 0) }
        )
        content.addView(about)

        page.addView(content)
        return page
    }

    private fun showTab(chat: Boolean) {
        onChatTab = chat
        chatPage.visibility = if (chat) View.VISIBLE else View.GONE
        settingsPage.visibility = if (chat) View.GONE else View.VISIBLE
        styleNavItem(navChat, chat)
        styleNavItem(navSettings, !chat)
        if (chat) hideKeyboard() else refreshSettings()
    }

    private fun refreshSettings() {
        settingsStatus.text = statusText.text
        settingsStatus.setTextColor(statusText.currentTextColor)
        settingsAddress.text = if (baseUrl.isBlank()) "Not paired" else baseUrl
    }

    private fun reconnectNow() {
        when {
            token.isNotBlank() -> openChatSocket()
            baseUrl.isNotBlank() && deviceToken.isNotBlank() -> restorePairedDevice()
            else -> {
                showConnectionUi()
                showTab(true)
            }
        }
    }

    private fun forgetDevice() {
        AlertDialog.Builder(this)
            .setTitle("Forget this PC?")
            .setMessage("Maya will disconnect and you will need to scan a new QR code to pair again.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Forget") { _, _ ->
                cancelScheduledReconnect()
                stopSpeechToText()
                stopPhoneMic()
                chatSocket?.cancel()
                chatSocket = null
                token = ""
                deviceToken = ""
                baseUrl = ""
                activeClient = null
                prefs.edit().remove("device_token").remove("base_url").apply()
                setStatus("Offline")
                showConnectionUi()
                addMessage("System", "This device was forgotten. Scan a new QR code to pair again.")
                showTab(true)
            }
            .show()
    }

    private fun showHeaderMenu(anchor: View) {
        val menu = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded(C_ASSISTANT_BUBBLE, 16, C_BORDER)
            setPadding(dp(6), dp(6), dp(6), dp(6))
        }
        val popup = PopupWindow(menu, dp(210), LinearLayout.LayoutParams.WRAP_CONTENT, true).apply {
            setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            elevation = dp(10).toFloat()
        }
        fun item(label: String, glyph: Glyph, iconColor: Int, action: () -> Unit) {
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(10), dp(11), dp(10), dp(11))
                setOnClickListener {
                    popup.dismiss()
                    action()
                }
            }
            row.addView(IconView(this, glyph, iconColor, 0), LinearLayout.LayoutParams(dp(16), dp(16)))
            row.addView(text(label, 13f, C_TEXT, false).apply { setPadding(dp(10), 0, 0, 0) })
            menu.addView(row)
        }
        item("New conversation", Glyph.PLUS, C_TEAL) {
            chatColumn.removeAllViews()
            addMessage("Maya", "New conversation started. How can I help?")
            showTab(true)
        }
        item("Wake PC", Glyph.MIC, C_INDIGO_LIGHT) { wakePc() }
        item("Settings", Glyph.GEAR, C_ICON) { showTab(false) }
        popup.showAsDropDown(anchor, anchor.width - dp(210), 0)
    }

    private fun showPairedUi() {
        runOnUiThread {
            heroCard.visibility = View.GONE
            connectCard.visibility = View.GONE
            chipsRow.visibility = View.VISIBLE
            conversationCard.visibility = View.VISIBLE
            conversationCard.requestLayout()
        }
    }

    private fun showConnectionUi() {
        heroCard.visibility = View.VISIBLE
        connectCard.visibility = View.VISIBLE
        chipsRow.visibility = View.GONE
        conversationCard.visibility = View.VISIBLE
        root.requestLayout()
    }

    private fun card(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(16), dp(16), dp(16), dp(16))
        background = rounded(C_PANEL, 20, C_BORDER)
    }

    private fun sectionTitle(title: String, subtitle: String): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        addView(text(title, 10f, C_INDIGO_LIGHT, true).apply { letterSpacing = 0.08f })
        addView(text(subtitle, 15f, C_TEXT, true).apply { setPadding(0, dp(4), 0, 0) })
    }

    private fun text(value: String, size: Float, color: Int, bold: Boolean): TextView = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(color)
        if (bold) typeface = Typeface.create("sans-serif", Typeface.BOLD)
        includeFontPadding = true
    }

    private fun primaryButton(caption: String, color: Int, action: () -> Unit): Button = Button(this).apply {
        text = caption
        textSize = 12f
        isAllCaps = false
        typeface = Typeface.DEFAULT_BOLD
        setTextColor(Color.WHITE)
        background = rounded(color, 12, C_INDIGO_LIGHT)
        minHeight = 0
        minimumHeight = 0
        minimumWidth = 0
        stateListAnimator = null
        setPadding(dp(8), 0, dp(8), 0)
        setOnClickListener { action() }
    }

    private fun outlineButton(caption: String, textColor: Int, action: () -> Unit): Button = Button(this).apply {
        text = caption
        textSize = 12f
        isAllCaps = false
        typeface = Typeface.DEFAULT_BOLD
        setTextColor(textColor)
        background = rounded(C_BUTTON, 12, C_BORDER)
        minHeight = 0
        minimumHeight = 0
        minimumWidth = 0
        stateListAnimator = null
        setPadding(dp(8), 0, dp(8), 0)
        setOnClickListener { action() }
    }

    private fun chip(label: String, fill: Int, stroke: Int, color: Int): TextView = TextView(this).apply {
        text = label
        textSize = 11.5f
        setTextColor(color)
        typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
        setSingleLine(true)
        setPadding(dp(14), dp(8), dp(14), dp(8))
        background = pillDrawable(fill, stroke)
        setOnClickListener {
            messageInput.setText(label)
            messageInput.setSelection(label.length)
            sendMessage()
        }
    }

    private fun navItem(glyph: Glyph, label: String, onClick: () -> Unit): NavItem {
        val icon = IconView(this, glyph, C_ICON, dp(2))

        val pill = LinearLayout(this).apply {
            gravity = Gravity.CENTER
        }
        pill.addView(icon, LinearLayout.LayoutParams(dp(24), dp(24)))

        val caption = text(label, 11f, C_ICON, false).apply {
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            gravity = Gravity.CENTER
            setPadding(0, dp(3), 0, 0)
        }

        val itemRoot = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setOnClickListener { onClick() }
        }

        itemRoot.addView(pill, LinearLayout.LayoutParams(dp(60), dp(30)))
        itemRoot.addView(caption, LinearLayout.LayoutParams(-1, -2))

        return NavItem(itemRoot, pill, icon, caption)
    }

    private fun styleNavItem(item: NavItem, active: Boolean) {
        item.pill.background = if (active) pillDrawable(C_NAV_PILL, C_NAV_PILL) else null
        item.icon.setTint(if (active) C_INDIGO_LIGHT else C_ICON)
        item.label.setTextColor(if (active) C_INDIGO_LIGHT else C_ICON)
    }

    private fun divider(): View = View(this).apply { setBackgroundColor(C_DIVIDER) }

    private fun rounded(fill: Int, radius: Int, stroke: Int): GradientDrawable = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = dp(radius).toFloat()
        setStroke(dp(1), stroke)
    }

    private fun pillDrawable(fill: Int, stroke: Int): GradientDrawable = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = dp(999).toFloat()
        setStroke(dp(1), stroke)
    }

    private fun statusDotDrawable(color: Int): GradientDrawable = GradientDrawable().apply {
        shape = GradientDrawable.OVAL
        setColor(color)
        setStroke(dp(2), C_BG)
    }

    private fun bubbleDrawable(fill: Int, stroke: Int, isUser: Boolean): GradientDrawable = GradientDrawable().apply {
        setColor(fill)
        setStroke(dp(1), stroke)
        val r = dp(16).toFloat()
        val s = dp(5).toFloat()
        // Corner order: top-left, top-right, bottom-right, bottom-left
        cornerRadii = if (isUser) {
            floatArrayOf(r, r, s, s, r, r, r, r)
        } else {
            floatArrayOf(s, s, r, r, r, r, r, r)
        }
    }

    private fun marginBottom(value: Int): LinearLayout.LayoutParams =
        LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(value) }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun toast(message: String) = Toast.makeText(this, message, Toast.LENGTH_LONG).show()

    private fun setStatus(message: String, color: Int = C_GOLD) {
        runOnUiThread {
            statusText.text = message
            statusText.setTextColor(color)
            statusDot.background = statusDotDrawable(color)
            if (::settingsStatus.isInitialized) {
                settingsStatus.text = message
                settingsStatus.setTextColor(color)
            }
        }
    }

    // --------------------------------------------------------------- pairing

    private fun handleIncomingIntent(intent: Intent) {
        val uri = intent.data ?: return
        when {
            uri.scheme == "mayaremote" && uri.host == "connect" -> {
                val target = uri.getQueryParameter("url")
                if (!target.isNullOrBlank()) pairWithAutoLoginUrl(target)
                else toast("This Maya pairing link is incomplete")
            }
            (uri.scheme == "http" || uri.scheme == "https") && uri.path == "/auto-login" ->
                pairWithAutoLoginUrl(uri.toString())
        }
    }

    private fun handlePairingInput(raw: String) {
        try {
            val value = Uri.parse(raw)
            val target = if (value.scheme == "mayaremote") value.getQueryParameter("url") else raw
            if (target.isNullOrBlank()) throw IllegalArgumentException("Missing URL")
            pairWithAutoLoginUrl(target)
        } catch (_: Exception) {
            toast("Invalid pairing link")
        }
    }

    private fun pairWithAutoLoginUrl(rawUrl: String) {
        val uri = Uri.parse(rawUrl)
        val scheme = uri.scheme ?: ""
        val host = uri.host ?: ""
        val path = uri.path ?: ""
        val port = if (uri.port > 0) uri.port else if (scheme == "https") 443 else 80
        if ((scheme != "http" && scheme != "https") || host.isBlank() || path != "/auto-login" || !isAllowedLanHost(host, port)) {
            toast("This is not a valid local Maya pairing URL")
            return
        }
        baseUrl = "$scheme://$host:$port"
        chatSocket?.cancel()
        token = ""
        setStatus("Preparing connection...")
        prepareClientForUrl(baseUrl) { prepared ->
            if (prepared == null) {
                setStatus("Connection not trusted")
                return@prepareClientForUrl
            }
            activeClient = prepared
            completePairing(rawUrl, prepared)
        }
    }

    private fun isAllowedLanHost(host: String, port: Int): Boolean {
        if (port != 8000 && port != 8001) return false
        val parts = host.split('.')
        if (parts.size != 4) return false
        val octets = parts.map { it.toIntOrNull() ?: return false }
        if (octets.any { it !in 0..255 }) return false
        return octets[0] == 10 ||
                (octets[0] == 192 && octets[1] == 168) ||
                (octets[0] == 172 && octets[1] in 16..31)
    }

    /**
     * The desktop can optionally use a per-install self-signed HTTPS cert.
     * For HTTPS, show the certificate fingerprint before trusting it, then pin
     * that exact certificate for this host:port. No credentials are sent during
     * the fingerprint probe. Plain HTTP remains the desktop server's default.
     */
    private fun prepareClientForUrl(url: String, callback: (OkHttpClient?) -> Unit) {
        val uri = Uri.parse(url)
        if (uri.scheme != "https") {
            callback(defaultClient)
            return
        }
        val host = uri.host ?: run { callback(null); return }
        val port = if (uri.port > 0) uri.port else 443
        val pinKey = "tls_pin_${host}_$port"
        val savedPin = prefs.getString(pinKey, null)
        if (!savedPin.isNullOrBlank()) {
            callback(buildPinnedClient(savedPin))
            return
        }
        setStatus("Checking PC certificate...")
        Thread {
            try {
                val fingerprint = captureCertificateFingerprint(host, port)
                runOnUiThread {
                    AlertDialog.Builder(this)
                        .setTitle("Trust your PC's local certificate?")
                        .setMessage(
                            "Maya found a self-signed HTTPS certificate for $host:$port. " +
                                    "Only trust this if it is your own PC on your trusted Wi-Fi network.\n\n" +
                                    "SHA-256 fingerprint:\n$fingerprint\n\n" +
                                    "The app will remember this exact certificate."
                        )
                        .setNegativeButton("Cancel") { _, _ -> callback(null) }
                        .setPositiveButton("Trust this PC") { _, _ ->
                            prefs.edit().putString(pinKey, fingerprint).apply()
                            callback(buildPinnedClient(fingerprint))
                        }
                        .setCancelable(false)
                        .show()
                }
            } catch (e: Exception) {
                runOnUiThread {
                    toast("Couldn't verify the PC certificate: ${e.localizedMessage}")
                    callback(null)
                }
            }
        }.apply { name = "MayaTlsFingerprint"; start() }
    }

    private fun captureCertificateFingerprint(host: String, port: Int): String {
        val trustAll = object : X509TrustManager {
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
            override fun checkClientTrusted(chain: Array<out X509Certificate>, authType: String) = Unit
            override fun checkServerTrusted(chain: Array<out X509Certificate>, authType: String) = Unit
        }
        val context = SSLContext.getInstance("TLS")
        context.init(null, arrayOf<TrustManager>(trustAll), SecureRandom())
        val socket = context.socketFactory.createSocket() as SSLSocket
        try {
            socket.connect(InetSocketAddress(host, port), 9000)
            socket.soTimeout = 9000
            socket.startHandshake()
            val cert = socket.session.peerCertificates.firstOrNull() as? X509Certificate
                ?: throw CertificateException("Server did not provide an X.509 certificate")
            return MessageDigest.getInstance("SHA-256").digest(cert.encoded)
                .joinToString("") { "%02X".format(it) }
        } finally {
            try { socket.close() } catch (_: Exception) { }
        }
    }

    private fun buildPinnedClient(expectedFingerprint: String): OkHttpClient {
        val pinningTrustManager = object : X509TrustManager {
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
            override fun checkClientTrusted(chain: Array<out X509Certificate>, authType: String) = Unit
            override fun checkServerTrusted(chain: Array<out X509Certificate>, authType: String) {
                val certificate = chain.firstOrNull() ?: throw CertificateException("No server certificate")
                val actual = MessageDigest.getInstance("SHA-256").digest(certificate.encoded)
                    .joinToString("") { "%02X".format(it) }
                if (!actual.equals(expectedFingerprint, ignoreCase = true)) {
                    throw CertificateException("The PC certificate changed. Pair again and verify the new fingerprint.")
                }
            }
        }
        val context = SSLContext.getInstance("TLS")
        context.init(null, arrayOf<TrustManager>(pinningTrustManager), SecureRandom())
        return OkHttpClient.Builder()
            .sslSocketFactory(context.socketFactory, pinningTrustManager)
            .connectTimeout(12, TimeUnit.SECONDS)
            .readTimeout(35, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    private fun completePairing(rawUrl: String, client: OkHttpClient) {
        setStatus("Pairing...")
        val request = Request.Builder().url(rawUrl).get().build()
        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                setStatus("Pairing failed")
                runOnUiThread {
                    addMessage(
                        "System",
                        "Couldn't reach your PC: ${e.localizedMessage ?: "network error"}. Check Wi-Fi and PC firewall."
                    )
                }
            }

            override fun onResponse(call: Call, response: Response) {
                val body = response.body?.string().orEmpty()
                val successful = response.isSuccessful
                response.close()
                val newToken = Regex("sessionStorage\\.setItem\\('maya_token','([^']+)'\\)")
                    .find(body)?.groupValues?.getOrNull(1)
                val newDeviceToken = Regex("localStorage\\.setItem\\('maya_device_token','([^']+)'\\)")
                    .find(body)?.groupValues?.getOrNull(1)
                if (!successful || newToken.isNullOrBlank()) {
                    setStatus("Pairing failed")
                    runOnUiThread {
                        addMessage(
                            "System",
                            "Pairing key expired or invalid. Press Remote Control on your PC to generate a fresh QR code."
                        )
                    }
                    return
                }
                token = newToken
                deviceToken = newDeviceToken.orEmpty()
                prefs.edit()
                    .putString("base_url", baseUrl)
                    .putString("device_token", deviceToken)
                    .apply()
                runOnUiThread {
                    showPairedUi()
                    setStatus("Connected", C_TEAL)
                    addMessage("System", "Maya connected to your PC.")
                    openChatSocket()
                }
            }
        })
    }

    private fun restorePairedDevice() {
        baseUrl = prefs.getString("base_url", "") ?: ""
        deviceToken = prefs.getString("device_token", "") ?: ""
        if (baseUrl.isBlank() || deviceToken.isBlank()) return
        setStatus("Reconnecting...")
        prepareClientForUrl(baseUrl) { prepared ->
            if (prepared == null) {
                setStatus("PC not trusted")
                return@prepareClientForUrl
            }
            activeClient = prepared
            val json = JSONObject().put("device_token", deviceToken).toString()
            val request = Request.Builder()
                .url("$baseUrl/api/device-login")
                .post(json.toRequestBody("application/json".toMediaTypeOrNull()))
                .build()
            prepared.newCall(request).enqueue(object : Callback {
                override fun onFailure(call: Call, e: IOException) {
                    setStatus("PC offline")
                    runOnUiThread {
                        addMessage(
                            "System",
                            "Your PC is not reachable. Maya will retry when the connection is available."
                        )
                    }
                    scheduleReconnect()
                }

                override fun onResponse(call: Call, response: Response) {
                    val statusCode = response.code
                    val data = response.body?.string().orEmpty()
                    response.close()
                    val jsonResponse = try { JSONObject(data) } catch (_: Exception) { JSONObject() }
                    val restoredToken = jsonResponse.optString("token")
                    if (statusCode in 200..299 && jsonResponse.optBoolean("ok") && restoredToken.isNotBlank()) {
                        token = restoredToken
                        runOnUiThread {
                            showPairedUi()
                            setStatus("Connected", C_TEAL)
                            addMessage("System", "Maya reconnected to your PC.")
                            openChatSocket()
                        }
                    } else if (statusCode in 400..499) {
                        prefs.edit().remove("device_token").apply()
                        deviceToken = ""
                        setStatus("Pair again")
                        runOnUiThread {
                            showConnectionUi()
                            addMessage("System", "This device pairing is no longer valid. Scan a new QR code.")
                        }
                    } else {
                        setStatus("PC offline")
                        scheduleReconnect()
                    }
                }
            })
        }
    }

    // --------------------------------------------------------------- chat API

    private fun openChatSocket() {
        if (token.isBlank() || baseUrl.isBlank()) return
        chatSocket?.cancel()
        val wsBase = baseUrl.replaceFirst("https://", "wss://").replaceFirst("http://", "ws://")
        val request = Request.Builder().url("$wsBase/ws?token=${Uri.encode(token)}").build()
        chatSocket = (activeClient ?: defaultClient).newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                if (chatSocket !== webSocket) return
                reconnectAttempt = 0
                cancelScheduledReconnect()
                setStatus("Live connection", C_TEAL)
                loadGatewayCapabilities()
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                if (chatSocket !== webSocket) return
                try {
                    val event = JSONObject(text)
                    when (event.optString("type")) {
                        "log" -> {
                            val rawSpeaker = event.optString("speaker", "Maya")
                            val who = when (rawSpeaker.lowercase(Locale.getDefault())) {
                                "maya", "assistant" -> "Maya"
                                "user" -> "You"
                                else -> rawSpeaker
                            }
                            val message = event.optString("text")
                            if (message.isNotBlank()) runOnUiThread { addMessage(who, message) }
                        }
                        "sys" -> {
                            val message = event.optString("text")
                            if (message.isNotBlank()) runOnUiThread { addMessage("System", message) }
                        }
                        "status" -> setStatus(event.optString("state", "Connected"), C_TEAL)
                        "wake" -> runOnUiThread { addMessage("Maya", "Wake word detected. Connecting...") }
                        "file_received" -> runOnUiThread { addMessage("System", "File received: ${event.optString("name")}") }
                    }
                } catch (_: Exception) { }
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                if (chatSocket !== webSocket) return
                chatSocket = null
                setStatus("Connection lost")
                runOnUiThread {
                    addMessage("System", "Live connection lost. Maya will try to reconnect automatically.")
                }
                scheduleReconnect()
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                if (chatSocket !== webSocket) return
                chatSocket = null
                setStatus("Disconnected")
                scheduleReconnect()
            }
        })
    }

    /** Read the desktop Gateway's advertised protocol limits. Older desktop builds
     * may not expose this endpoint, so retain a conservative local fallback and
     * let the server remain authoritative for final validation.
     */
    private fun loadGatewayCapabilities() {
        if (baseUrl.isBlank() || token.isBlank()) return
        val request = Request.Builder()
            .url("$baseUrl/api/gateway/capabilities")
            .header("Authorization", "Bearer $token")
            .get()
            .build()
        (activeClient ?: defaultClient).newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                // Backward compatibility: the older server may not have this route.
            }

            override fun onResponse(call: Call, response: Response) {
                val body = response.body?.string().orEmpty()
                val successful = response.isSuccessful
                response.close()
                if (!successful) return
                val capabilities = try { JSONObject(body) } catch (_: Exception) { return }
                val advertisedLimit = sequenceOf(
                    "max_command_length", "max_command_chars", "max_text_length"
                ).map { key -> capabilities.optInt(key, 0) }
                    .firstOrNull { it > 0 }
                if (advertisedLimit != null) {
                    maxCommandLength = advertisedLimit.coerceIn(1, MAX_ALLOWED_COMMAND_LENGTH)
                }
            }
        })
    }

    private fun cancelScheduledReconnect() {
        reconnectRunnable?.let(mainHandler::removeCallbacks)
        reconnectRunnable = null
    }

    private fun scheduleReconnect() {
        if (!activityStarted) return
        if (token.isBlank() && (deviceToken.isBlank() || baseUrl.isBlank())) return
        if (reconnectRunnable != null) return
        val delaySeconds = (1L shl reconnectAttempt.coerceAtMost(5)).coerceAtMost(30L)
        reconnectAttempt += 1
        val task = Runnable {
            reconnectRunnable = null
            refreshDeviceSessionAndReconnect()
        }
        reconnectRunnable = task
        mainHandler.postDelayed(task, delaySeconds * 1000L)
    }

    /** Refresh the short-lived session with the saved device credential before
     * reconnecting the WebSocket. Commands are never automatically replayed.
     */
    private fun refreshDeviceSessionAndReconnect() {
        if (baseUrl.isBlank()) return
        if (deviceToken.isBlank()) {
            if (token.isNotBlank()) openChatSocket() else setStatus("Pair again")
            return
        }
        setStatus("Reconnecting...")
        val payload = JSONObject().put("device_token", deviceToken).toString()
        val request = Request.Builder()
            .url("$baseUrl/api/device-login")
            .post(payload.toRequestBody("application/json".toMediaTypeOrNull()))
            .build()
        (activeClient ?: defaultClient).newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                setStatus("PC offline")
                scheduleReconnect()
            }

            override fun onResponse(call: Call, response: Response) {
                val statusCode = response.code
                val body = response.body?.string().orEmpty()
                response.close()
                val result = try { JSONObject(body) } catch (_: Exception) { JSONObject() }
                val refreshedToken = result.optString("token")
                if (statusCode in 200..299 && result.optBoolean("ok") && refreshedToken.isNotBlank()) {
                    token = refreshedToken
                    openChatSocket()
                } else if (statusCode in 400..499) {
                    token = ""
                    deviceToken = ""
                    prefs.edit().remove("device_token").apply()
                    setStatus("Pair again")
                    runOnUiThread {
                        showConnectionUi()
                        addMessage("System", "This device pairing is no longer valid. Scan a new QR code.")
                    }
                } else {
                    setStatus("PC offline")
                    scheduleReconnect()
                }
            }
        })
    }

    private fun sendMessage() {
        val command = messageInput.text.toString().trim()
        if (command.isBlank()) return
        if (token.isBlank()) {
            toast("Connect Maya to your PC first")
            return
        }
        val commandLength = command.codePointCount(0, command.length)
        if (commandLength > maxCommandLength) {
            addMessage("System", "This command is too long ($commandLength characters). Maximum: $maxCommandLength.")
            return
        }
        messageInput.setText("")
        hideKeyboard()
        addMessage("You", command)
        val json = JSONObject().put("text", command).toString()
        val request = Request.Builder()
            .url("$baseUrl/api/command")
            .header("Authorization", "Bearer $token")
            .post(json.toRequestBody("application/json".toMediaTypeOrNull()))
            .build()
        (activeClient ?: defaultClient).newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = runOnUiThread {
                addMessage("System", "Couldn't send command: ${e.localizedMessage}")
            }

            override fun onResponse(call: Call, response: Response) {
                val ok = response.isSuccessful
                val error = response.body?.string().orEmpty()
                response.close()
                if (!ok) runOnUiThread { addMessage("System", "PC rejected the command ($error)") }
            }
        })
    }

    // ------------------------------------------------------ wake & live mic API

    private fun wakePc() {
        if (token.isBlank() || baseUrl.isBlank()) {
            toast("Connect Maya to your PC first")
            return
        }
        val request = Request.Builder()
            .url("$baseUrl/api/wake")
            .header("Authorization", "Bearer $token")
            .post("{}".toRequestBody("application/json".toMediaTypeOrNull()))
            .build()
        (activeClient ?: defaultClient).newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = runOnUiThread {
                addMessage("System", "Couldn't wake PC: ${e.localizedMessage}")
            }

            override fun onResponse(call: Call, response: Response) {
                val ok = response.isSuccessful
                response.close()
                runOnUiThread {
                    if (ok) addMessage("System", "Wake signal sent to your PC.")
                    else addMessage("System", "PC rejected the wake signal.")
                }
            }
        })
    }

    private fun togglePhoneMic() {
        if (sttListening) {
            finishSpeechToTextAndSend()
            return
        }
        if (micStreaming.get()) {
            stopPhoneMic(notify = true, flushSilence = true)
            return
        }
        if (token.isBlank() || baseUrl.isBlank()) {
            toast("Connect Maya to your PC first")
            return
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), recordAudioRequest)
            return
        }
        startVoiceInput()
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == recordAudioRequest) {
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                startVoiceInput()
            } else {
                addMessage("System", "Microphone permission is required to stream your voice to the PC.")
            }
        }
    }

    private fun formatDuration(ms: Long): String {
        val totalSecs = (ms / 1000L).coerceAtLeast(0L)
        return String.format(Locale.getDefault(), "%d:%02d", totalSecs / 60L, totalSecs % 60L)
    }

    private fun startMicTimer() {
        stopMicTimer()
        micStartMs = System.currentTimeMillis()
        val task = object : Runnable {
            override fun run() {
                if (!micStreaming.get()) return
                val elapsed = formatDuration(System.currentTimeMillis() - micStartMs)
                setStatus("Recording $elapsed — tap send", C_TEAL)
                if (::messageInput.isInitialized) {
                    messageInput.hint = "Recording $elapsed — tap send arrow"
                }
                mainHandler.postDelayed(this, 500L)
            }
        }
        micTimerRunnable = task
        mainHandler.post(task)
    }

    private fun stopMicTimer() {
        micTimerRunnable?.let(mainHandler::removeCallbacks)
        micTimerRunnable = null
    }

    private fun onComposerActionClick() {
        val recording = sttListening || micStreaming.get()
        if (recording) {
            togglePhoneMic()
            return
        }
        val hasText = ::messageInput.isInitialized && messageInput.text.toString().isNotBlank()
        if (hasText) {
            sendMessage()
        } else {
            togglePhoneMic()
        }
    }

    private fun refreshComposerActionButton() {
        runOnUiThread {
            if (!::micButton.isInitialized) return@runOnUiThread
            val recording = sttListening || micStreaming.get()
            val hasText = ::messageInput.isInitialized && messageInput.text.toString().isNotBlank()
            val gradientBg = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(C_INDIGO, C_TEAL)
            ).apply { cornerRadius = dp(12).toFloat() }
            when {
                recording -> {
                    micButton.setGlyph(Glyph.SEND)
                    micButton.setTint(Color.WHITE)
                    micButton.background = rounded(C_TEAL, 12, C_MIC_ACTIVE_STROKE)
                    micButton.contentDescription = "Send voice message"
                }
                hasText -> {
                    micButton.setGlyph(Glyph.SEND)
                    micButton.setTint(Color.WHITE)
                    micButton.background = gradientBg
                    micButton.contentDescription = "Send message"
                }
                else -> {
                    micButton.setGlyph(Glyph.MIC)
                    micButton.setTint(Color.WHITE)
                    micButton.background = gradientBg
                    micButton.contentDescription = "Voice message"
                }
            }
        }
    }

    private fun updateMicButtonUi(active: Boolean) {
        runOnUiThread {
            if (::messageInput.isInitialized) {
                messageInput.hint = if (active) {
                    "Listening… tap send when done"
                } else {
                    "Ask Maya_Assistant anything..."
                }
            }
            refreshComposerActionButton()
        }
    }

    private fun startVoiceInput() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return
        if (SpeechRecognizer.isRecognitionAvailable(this)) {
            startSpeechToText()
        } else {
            launchSystemSpeechDialog()
        }
    }

    private fun startSpeechToText() {
        stopSpeechToText()
        sttLastText = ""
        val rec = try {
            SpeechRecognizer.createSpeechRecognizer(this)
        } catch (_: Exception) {
            launchSystemSpeechDialog()
            return
        }
        speechRecognizer = rec
        rec.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {
                sttListening = true
                updateMicButtonUi(true)
                setStatus("Listening…", C_TEAL)
                runOnUiThread {
                    messageInput.hint = "Speak now… tap send when done"
                }
            }
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {
                setStatus("Transcribing…", C_TEAL)
            }
            override fun onError(error: Int) {
                val pending = sttLastText.trim()
                stopSpeechToText()
                if (pending.isNotBlank()) {
                    sendTranscribedText(pending)
                } else {
                    val msg = when (error) {
                        SpeechRecognizer.ERROR_NO_MATCH -> "No speech heard. Try again."
                        SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> "Listening timed out."
                        SpeechRecognizer.ERROR_AUDIO -> "Audio recording error."
                        SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT ->
                            "Network error during speech recognition."
                        else -> "Speech recognition error ($error)."
                    }
                    runOnUiThread { addMessage("System", msg) }
                }
            }
            override fun onResults(results: Bundle?) {
                val text = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull().orEmpty().trim()
                val finalText = if (text.isNotBlank()) text else sttLastText.trim()
                stopSpeechToText()
                if (finalText.isNotBlank()) {
                    sendTranscribedText(finalText)
                }
            }
            override fun onPartialResults(partialResults: Bundle?) {
                val partial = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull().orEmpty().trim()
                if (partial.isNotBlank()) {
                    sttLastText = partial
                    runOnUiThread {
                        messageInput.setText(partial)
                        messageInput.setSelection(partial.length)
                    }
                }
            }
            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.getDefault().toLanguageTag())
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        }
        try {
            rec.startListening(intent)
        } catch (_: Exception) {
            stopSpeechToText()
            launchSystemSpeechDialog()
        }
    }

    private fun finishSpeechToTextAndSend() {
        val pending = messageInput.text.toString().trim().ifBlank { sttLastText.trim() }
        try { speechRecognizer?.stopListening() } catch (_: Exception) { }
        if (pending.isNotBlank()) {
            stopSpeechToText()
            sendTranscribedText(pending)
        }
    }

    private fun sendTranscribedText(spoken: String) {
        runOnUiThread {
            messageInput.setText(spoken)
            messageInput.setSelection(spoken.length)
            sendMessage()
        }
    }

    private fun stopSpeechToText() {
        sttListening = false
        val rec = speechRecognizer
        speechRecognizer = null
        try { rec?.cancel() } catch (_: Exception) { }
        try { rec?.destroy() } catch (_: Exception) { }
        updateMicButtonUi(false)
        if (chatSocket != null) setStatus("Live connection", C_TEAL)
    }

    private fun launchSystemSpeechDialog() {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak to Maya…")
        }
        try {
            startActivityForResult(intent, speechIntentRequest)
        } catch (_: Exception) {
            startPhoneMic()
        }
    }

    private fun startPhoneMic() {
        if (micStreaming.get()) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return

        val sampleRate = 16000
        val channelConfig = AudioFormat.CHANNEL_IN_MONO
        val encoding = AudioFormat.ENCODING_PCM_16BIT
        val minBuf = AudioRecord.getMinBufferSize(sampleRate, channelConfig, encoding)
        if (minBuf <= 0) {
            addMessage("System", "Couldn't initialize microphone buffer on this device.")
            return
        }
        val bufferSize = maxOf(minBuf * 2, 4096)

        val recorder = try {
            AudioRecord(
                MediaRecorder.AudioSource.VOICE_RECOGNITION,
                sampleRate,
                channelConfig,
                encoding,
                bufferSize
            )
        } catch (e: SecurityException) {
            addMessage("System", "Microphone permission denied: ${e.localizedMessage}")
            return
        } catch (e: Exception) {
            addMessage("System", "Couldn't open microphone: ${e.localizedMessage}")
            return
        }

        if (recorder.state != AudioRecord.STATE_INITIALIZED) {
            recorder.release()
            addMessage("System", "Microphone failed to initialize.")
            return
        }

        micStreaming.set(true)
        audioRecord = recorder
        updateMicButtonUi(true)

        val wsBase = baseUrl.replaceFirst("https://", "wss://").replaceFirst("http://", "ws://")
        val request = Request.Builder()
            .url("$wsBase/ws/phone-audio?token=${Uri.encode(token)}")
            .build()

        val ws = (activeClient ?: defaultClient).newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                if (audioSocket !== webSocket || !micStreaming.get()) return
                startMicTimer()
                runOnUiThread { addMessage("System", "Listening… tap the send button when you finish speaking.") }
                startAudioCaptureLoop(recorder, webSocket, bufferSize)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                if (audioSocket !== webSocket) return
                runOnUiThread {
                    addMessage("System", "Microphone stream error: ${t.localizedMessage ?: "connection lost"}")
                }
                stopPhoneMic(notify = false)
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                if (audioSocket !== webSocket) return
                stopPhoneMic(notify = false)
            }
        })
        audioSocket = ws
    }

    private fun startAudioCaptureLoop(recorder: AudioRecord, ws: WebSocket, chunkBytes: Int) {
        val thread = Thread({
            val pcm = ByteArray(minOf(chunkBytes, 2048))
            try {
                recorder.startRecording()
                while (micStreaming.get() && audioSocket === ws) {
                    val read = recorder.read(pcm, 0, pcm.size)
                    if (read > 0) {
                        ws.send(pcm.toByteString(0, read))
                    } else if (read < 0) {
                        break
                    }
                }
            } catch (_: Exception) {
                // Socket or recorder stopped; cleanup runs in stopPhoneMic.
            } finally {
                try {
                    if (recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) {
                        recorder.stop()
                    }
                } catch (_: Exception) { }
            }
        }, "MayaPhoneMic")
        audioThread = thread
        thread.start()
    }

    private fun stopPhoneMic(notify: Boolean = false, flushSilence: Boolean = false) {
        val wasActive = micStreaming.getAndSet(false)
        val elapsedMs = if (micStartMs > 0L) System.currentTimeMillis() - micStartMs else 0L
        stopMicTimer()
        micStartMs = 0L

        val ws = audioSocket
        audioSocket = null

        val thread = audioThread
        audioThread = null
        if (thread != null && thread !== Thread.currentThread()) {
            try { thread.join(300) } catch (_: InterruptedException) { }
        }

        val recorder = audioRecord
        audioRecord = null
        try {
            if (recorder != null) {
                if (recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) {
                    recorder.stop()
                }
                recorder.release()
            }
        } catch (_: Exception) { }

        // Brief silence tail (~384 ms @ 16 kHz mono 16-bit) so Gemini Live VAD triggers promptly
        if (flushSilence && ws != null) {
            try {
                val silence = ByteArray(2048).toByteString(0, 2048)
                repeat(6) { ws.send(silence) }
            } catch (_: Exception) { }
        }
        try {
            ws?.close(1000, "Mic stopped")
        } catch (_: Exception) { }

        updateMicButtonUi(false)
        if (wasActive) {
            if (chatSocket != null) setStatus("Live connection", C_TEAL)
            if (notify) {
                val label = if (flushSilence) "Voice message sent (${formatDuration(elapsedMs)})" else "Microphone stopped."
                val sender = if (flushSilence) "You" else "System"
                runOnUiThread { addMessage(sender, label) }
            }
        }
    }

    // --------------------------------------------------------- native files API

    private fun chooseFiles() {
        if (token.isBlank()) {
            toast("Connect Maya to your PC first")
            return
        }
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        startActivityForResult(intent, pickFilesRequest)
    }

    @Deprecated("Kept for API 23 compatibility with this project")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == speechIntentRequest) {
            if (resultCode == RESULT_OK && data != null) {
                val spoken = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                    ?.firstOrNull().orEmpty().trim()
                if (spoken.isNotBlank()) sendTranscribedText(spoken)
            }
            return
        }
        if (requestCode != pickFilesRequest || resultCode != RESULT_OK || data == null) return
        val uris = ArrayList<Uri>()
        data.clipData?.let { clip ->
            for (i in 0 until clip.itemCount) uris.add(clip.getItemAt(i).uri)
        } ?: data.data?.let { uris.add(it) }
        if (uris.isEmpty()) return
        uris.forEach { uploadFile(it) }
    }

    private fun uploadFile(uri: Uri) {
        val fileName = queryDisplayName(uri) ?: "attachment"
        val safeName = fileName.replace(Regex("[^A-Za-z0-9._-]"), "_").ifBlank { "attachment" }
        addMessage("You", "Uploading $fileName...")
        Thread {
            val temp = File(cacheDir, "maya_${System.currentTimeMillis()}_$safeName")
            try {
                contentResolver.openInputStream(uri)?.use { source ->
                    temp.outputStream().use { target -> source.copyTo(target) }
                } ?: throw IOException("Could not open selected file")
            } catch (e: Exception) {
                temp.delete()
                runOnUiThread { addMessage("System", "Couldn't read $fileName: ${e.localizedMessage}") }
                return@Thread
            }
            if (temp.length() > 500L * 1024L * 1024L) {
                temp.delete()
                runOnUiThread { toast("File is larger than the server limit (500 MB)") }
                return@Thread
            }
            val mime = contentResolver.getType(uri)?.toMediaTypeOrNull()
                ?: "application/octet-stream".toMediaTypeOrNull()
            val multipart = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart("file", fileName, temp.asRequestBody(mime))
                .build()
            val request = Request.Builder()
                .url("$baseUrl/api/upload")
                .header("Authorization", "Bearer $token")
                .post(multipart)
                .build()
            (activeClient ?: defaultClient).newCall(request).enqueue(object : Callback {
                override fun onFailure(call: Call, e: IOException) {
                    temp.delete()
                    runOnUiThread { addMessage("System", "Upload failed: ${e.localizedMessage}") }
                }

                override fun onResponse(call: Call, response: Response) {
                    val ok = response.isSuccessful
                    val body = response.body?.string().orEmpty()
                    response.close()
                    temp.delete()
                    runOnUiThread {
                        if (ok) addMessage("System", "$fileName uploaded to your PC.")
                        else addMessage("System", "Upload failed: $body")
                    }
                }
            })
        }.apply { name = "MayaFileUpload"; start() }
    }

    private fun queryDisplayName(uri: Uri): String? {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            val column = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (column >= 0 && cursor.moveToFirst()) return cursor.getString(column)
        }
        return uri.lastPathSegment
    }

    // -------------------------------------------------------------- messaging

    private fun addMessage(sender: String, message: String) {
        if (!::chatColumn.isInitialized || message.isBlank()) return
        val isUser = sender.equals("You", true)
        val isSystem = sender.equals("System", true)

        // Full-width wrapper: user bubbles hug the right edge, Maya the left, system messages centre.
        val wrapper = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = when {
                isUser -> Gravity.END
                isSystem -> Gravity.CENTER_HORIZONTAL
                else -> Gravity.START
            }
        }

        val bubble = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(10), dp(14), dp(10))
            background = when {
                isUser -> bubbleDrawable(C_USER_BUBBLE, C_INDIGO, true).apply {
                    colors = intArrayOf(C_INDIGO, C_INDIGO_DEEP)
                    orientation = GradientDrawable.Orientation.TL_BR
                }
                isSystem -> rounded(C_SYSTEM_BUBBLE, 14, C_SYSTEM_STROKE)
                else -> bubbleDrawable(C_ASSISTANT_BUBBLE, C_BORDER, false)
            }
        }
        val body = text(
            message,
            if (isSystem) 12.5f else 14f,
            when {
                isUser -> Color.WHITE
                isSystem -> C_SYSTEM_TEXT
                else -> C_TEXT
            },
            false
        ).apply {
            setLineSpacing(0f, 1.15f)
            maxWidth = (resources.displayMetrics.widthPixels * 0.78f).toInt()
            setTextIsSelectable(true)
        }
        bubble.addView(body)
        wrapper.addView(bubble, LinearLayout.LayoutParams(-2, -2))

        val stamp = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date())
        wrapper.addView(text(stamp, 10f, C_STAMP, false).apply {
            setPadding(dp(4), dp(4), dp(4), 0)
        }, LinearLayout.LayoutParams(-2, -2))

        chatColumn.addView(wrapper, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(12) })
        chatScroll.post { chatScroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun hideKeyboard() {
        try {
            val manager = getSystemService(Context.INPUT_METHOD_SERVICE) as InputMethodManager
            manager.hideSoftInputFromWindow(messageInput.windowToken, 0)
        } catch (_: Exception) { }
    }

    override fun onStart() {
        super.onStart()
        activityStarted = true
        if (token.isNotBlank() && chatSocket == null && reconnectRunnable == null) {
            scheduleReconnect()
        }
    }

    override fun onStop() {
        activityStarted = false
        cancelScheduledReconnect()
        stopSpeechToText()
        stopPhoneMic(notify = false)
        super.onStop()
    }

    override fun onDestroy() {
        cancelScheduledReconnect()
        stopSpeechToText()
        stopPhoneMic(notify = false)
        chatSocket?.close(1000, "Activity closed")
        chatSocket = null
        super.onDestroy()
    }

    @Deprecated("Kept for API 23 compatibility with this project")
    override fun onBackPressed() {
        if (!onChatTab) showTab(true) else super.onBackPressed()
    }

    companion object {
        private const val DEFAULT_MAX_COMMAND_LENGTH = 4000
        private const val MAX_ALLOWED_COMMAND_LENGTH = 100000
        private const val C_BG = 0xFF0F1117.toInt()
        private const val C_PANEL = 0xFF161923.toInt()
        private const val C_INPUT = 0xFF11141D.toInt()
        private const val C_BUTTON = 0xFF222738.toInt()
        private const val C_BORDER = 0xFF2A3042.toInt()
        private const val C_DIVIDER = 0xFF1C2130.toInt()
        private const val C_INDIGO = 0xFF6366F1.toInt()
        private const val C_INDIGO_DEEP = 0xFF4F46E5.toInt()
        private const val C_INDIGO_LIGHT = 0xFFA5B4FC.toInt()
        private const val C_TEAL = 0xFF14B8A6.toInt()
        private const val C_MIC_ACTIVE = 0xFFEB5B70.toInt()
        private const val C_MIC_ACTIVE_STROKE = 0xFFF2A0C2.toInt()
        private const val C_GOLD = 0xFFFBBF24.toInt()
        private const val C_MUTED = 0xFF7C849B.toInt()
        private const val C_SUBTLE = 0xFFB4BCD0.toInt()
        private const val C_ICON = 0xFF94A3B8.toInt()
        private const val C_STAMP = 0xFF6B7A99.toInt()
        private const val C_TEXT = 0xFFF3F4F8.toInt()
        private const val C_NAV_PILL = 0xFF23264F.toInt()
        private const val C_USER_BUBBLE = 0xFF24284A.toInt()
        private const val C_ASSISTANT_BUBBLE = 0xFF1A1E2B.toInt()
        private const val C_SYSTEM_BUBBLE = 0xFF132226.toInt()
        private const val C_SYSTEM_STROKE = 0xFF1B6F68.toInt()
        private const val C_SYSTEM_TEXT = 0xFF99F6E4.toInt()
    }
}

/** Bottom navigation entry (pill behind the icon + caption). */
private class NavItem(
    val root: LinearLayout,
    val pill: LinearLayout,
    val icon: IconView,
    val label: TextView
)

private enum class Glyph { SEND, MIC, ATTACH, CHAT, GEAR, MORE, PLUS }

/** Tiny canvas-drawn stroke icons (24x24 grid) so the UI needs no extra drawable resources. */
private class IconView(
    context: Context,
    private var glyph: Glyph,
    private var tint: Int,
    private val padPx: Int
) : View(context) {

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        strokeWidth = 2.1f
    }
    private val path = Path()

    fun setTint(color: Int) {
        tint = color
        invalidate()
    }

    fun setGlyph(newGlyph: Glyph) {
        glyph = newGlyph
        invalidate()
    }

    private fun Path.semi(x1: Float, y1: Float, x2: Float, y2: Float, r: Float) {
        val cx = (x1 + x2) / 2f
        val cy = (y1 + y2) / 2f
        val start = Math.toDegrees(Math.atan2((y1 - cy).toDouble(), (x1 - cx).toDouble())).toFloat()
        arcTo(RectF(cx - r, cy - r, cx + r, cy + r), start, 180f)
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val side = minOf(width, height) - 2 * padPx
        if (side <= 0) return
        val scale = side / 24f
        canvas.save()
        canvas.translate((width - side) / 2f, (height - side) / 2f)
        canvas.scale(scale, scale)
        paint.color = tint
        paint.style = Paint.Style.STROKE
        path.reset()
        when (glyph) {
            Glyph.SEND -> {
                canvas.drawLine(22f, 2f, 11f, 13f, paint)
                path.moveTo(22f, 2f)
                path.lineTo(15f, 22f)
                path.lineTo(11f, 13f)
                path.lineTo(2f, 9f)
                path.close()
                canvas.drawPath(path, paint)
            }
            Glyph.MIC -> {
                path.addRoundRect(RectF(9f, 2f, 15f, 13f), 3f, 3f, Path.Direction.CW)
                canvas.drawPath(path, paint)
                path.reset()
                path.arcTo(RectF(5f, 7f, 19f, 17f), 0f, 180f)
                canvas.drawPath(path, paint)
                canvas.drawLine(12f, 17f, 12f, 21.5f, paint)
                canvas.drawLine(8.5f, 21.5f, 15.5f, 21.5f, paint)
            }
            Glyph.ATTACH -> {
                path.moveTo(21.44f, 11.05f)
                path.lineTo(12.25f, 20.24f)
                path.semi(12.25f, 20.24f, 3.76f, 11.75f, 6f)
                path.lineTo(12.95f, 2.56f)
                path.semi(12.95f, 2.56f, 18.61f, 8.22f, 4f)
                path.lineTo(9.41f, 17.41f)
                path.semi(9.41f, 17.41f, 6.58f, 14.58f, 2f)
                path.lineTo(15.07f, 6.1f)
                canvas.drawPath(path, paint)
            }
            Glyph.CHAT -> {
                path.addRoundRect(RectF(3f, 3f, 21f, 17f), 3f, 3f, Path.Direction.CW)
                canvas.drawPath(path, paint)
                path.reset()
                path.moveTo(3f, 17f)
                path.lineTo(3f, 21.5f)
                path.lineTo(8f, 17f)
                canvas.drawPath(path, paint)
            }
            Glyph.GEAR -> {
                canvas.drawCircle(12f, 12f, 3f, paint)
                canvas.drawCircle(12f, 12f, 6.3f, paint)
                for (i in 0 until 8) {
                    val a = Math.toRadians(i * 45.0)
                    val c = Math.cos(a).toFloat()
                    val s = Math.sin(a).toFloat()
                    canvas.drawLine(12f + c * 6.3f, 12f + s * 6.3f, 12f + c * 9.6f, 12f + s * 9.6f, paint)
                }
            }
            Glyph.MORE -> {
                paint.style = Paint.Style.FILL
                canvas.drawCircle(12f, 5f, 1.7f, paint)
                canvas.drawCircle(12f, 12f, 1.7f, paint)
                canvas.drawCircle(12f, 19f, 1.7f, paint)
            }
            Glyph.PLUS -> {
                canvas.drawLine(12f, 4f, 12f, 20f, paint)
                canvas.drawLine(4f, 12f, 20f, 12f, paint)
            }
        }
        canvas.restore()
    }
}
