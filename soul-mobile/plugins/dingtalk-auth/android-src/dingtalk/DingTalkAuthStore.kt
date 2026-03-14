package com.soulstore.mobile.dingtalk

import android.content.Context
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.WritableMap

object DingTalkAuthStore {
  private const val PREFS_NAME = "soul_dingtalk_auth_result"
  private const val KEY_PRESENT = "present"
  private const val KEY_AUTH_CODE = "authCode"
  private const val KEY_STATE = "state"
  private const val KEY_ERROR = "error"
  private const val KEY_TYPE = "type"
  private const val KEY_RECEIVED_AT = "receivedAt"

  private fun prefs(context: Context) =
    context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

  private fun putNullableString(map: WritableMap, key: String, value: String?) {
    if (value.isNullOrBlank()) {
      map.putNull(key)
      return
    }
    map.putString(key, value)
  }

  fun clear(context: Context) {
    prefs(context).edit().clear().apply()
  }

  fun save(
    context: Context,
    authCode: String?,
    state: String?,
    error: String?,
    loginType: String?,
  ) {
    prefs(context).edit()
      .putBoolean(KEY_PRESENT, true)
      .putString(KEY_AUTH_CODE, authCode)
      .putString(KEY_STATE, state)
      .putString(KEY_ERROR, error)
      .putString(KEY_TYPE, loginType)
      .putLong(KEY_RECEIVED_AT, System.currentTimeMillis())
      .apply()
  }

  fun consume(context: Context): WritableMap? {
    val preferences = prefs(context)
    if (!preferences.getBoolean(KEY_PRESENT, false)) {
      return null
    }

    val result = Arguments.createMap()
    putNullableString(result, KEY_AUTH_CODE, preferences.getString(KEY_AUTH_CODE, null))
    putNullableString(result, KEY_STATE, preferences.getString(KEY_STATE, null))
    putNullableString(result, KEY_ERROR, preferences.getString(KEY_ERROR, null))
    putNullableString(result, KEY_TYPE, preferences.getString(KEY_TYPE, null))
    result.putDouble(KEY_RECEIVED_AT, preferences.getLong(KEY_RECEIVED_AT, 0L).toDouble())

    clear(context)
    return result
  }
}
