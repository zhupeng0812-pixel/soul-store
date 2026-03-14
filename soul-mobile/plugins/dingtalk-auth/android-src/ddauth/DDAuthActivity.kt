package com.soulstore.mobile.ddauth

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import com.android.dingtalk.openauth.utils.DDAuthConstant
import com.soulstore.mobile.MainActivity
import com.soulstore.mobile.dingtalk.DingTalkAuthStore

class DDAuthActivity : Activity() {
  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    handleIntent(intent)
  }

  override fun onNewIntent(intent: Intent?) {
    super.onNewIntent(intent)
    setIntent(intent)
    handleIntent(intent)
  }

  private fun handleIntent(intent: Intent?) {
    val authCode = intent?.getStringExtra(DDAuthConstant.CALLBACK_EXTRA_AUTH_CODE)
    val state = intent?.getStringExtra(DDAuthConstant.CALLBACK_EXTRA_STATE)
    val error = intent?.getStringExtra(DDAuthConstant.CALLBACK_EXTRA_ERROR)
    val loginType = intent?.getStringExtra(DDAuthConstant.CALLBACK_EXTRA_TYPE)

    DingTalkAuthStore.save(
      applicationContext,
      authCode = authCode,
      state = state,
      error = error,
      loginType = loginType,
    )

    val launchIntent = Intent(this, MainActivity::class.java).apply {
      addFlags(
        Intent.FLAG_ACTIVITY_NEW_TASK or
          Intent.FLAG_ACTIVITY_SINGLE_TOP or
          Intent.FLAG_ACTIVITY_CLEAR_TOP,
      )
    }
    startActivity(launchIntent)
    finish()
  }
}
