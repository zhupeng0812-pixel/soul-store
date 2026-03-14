package com.soulstore.mobile.dingtalk

import com.android.dingtalk.openauth.AuthLoginParam
import com.android.dingtalk.openauth.DDAuthApiFactory
import com.android.dingtalk.openauth.utils.DDAuthUtil
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.facebook.react.bridge.ReadableMap

class DingTalkAuthModule(
  reactContext: ReactApplicationContext,
) : ReactContextBaseJavaModule(reactContext) {

  override fun getName(): String = "DingTalkAuth"

  @ReactMethod
  fun getSdkStatus(promise: Promise) {
    try {
      val result = Arguments.createMap()
      result.putBoolean("available", true)
      result.putBoolean("installed", DDAuthUtil.isDDAppInstalled(reactApplicationContext))
      result.putBoolean("supportedApi", DDAuthUtil.isDDSupportAPI(reactApplicationContext))
      promise.resolve(result)
    } catch (error: Exception) {
      promise.reject("DINGTALK_SDK_STATUS_FAILED", error.message, error)
    }
  }

  @ReactMethod
  fun startLogin(options: ReadableMap, promise: Promise) {
    val activity = reactApplicationContext.currentActivity
    if (activity == null) {
      promise.reject("DINGTALK_SDK_NO_ACTIVITY", "Current activity is unavailable")
      return
    }

    try {
      val appId = options.getString("appId")?.trim().orEmpty()
      val redirectUri = options.getString("redirectUri")?.trim().orEmpty()
      val state = options.getString("state")?.trim().orEmpty()
      val nonce = options.getString("nonce")?.trim().orEmpty()
      val scope = options.getString("scope")?.trim().orEmpty()
      val responseType = options.getString("responseType")?.trim().orEmpty()
      val prompt = options.getString("prompt")?.trim().orEmpty()

      if (appId.isEmpty() || redirectUri.isEmpty() || state.isEmpty()) {
        promise.reject(
          "DINGTALK_SDK_INVALID_OPTIONS",
          "appId, redirectUri and state are required",
        )
        return
      }

      DingTalkAuthStore.clear(reactApplicationContext)

      val builder = AuthLoginParam.AuthLoginParamBuilder.newBuilder()
        .appId(appId)
        .redirectUri(redirectUri)
        .state(state)
        .nonce(nonce.ifEmpty { state })
        .scope(scope.ifEmpty { "openid" })
        .responseType(responseType.ifEmpty { "code" })
        .prompt(prompt.ifEmpty { "consent" })

      DDAuthApiFactory.createDDAuthApi(activity, builder.build()).authLogin()

      val result = Arguments.createMap()
      result.putBoolean("started", true)
      result.putBoolean("installed", DDAuthUtil.isDDAppInstalled(reactApplicationContext))
      result.putBoolean("supportedApi", DDAuthUtil.isDDSupportAPI(reactApplicationContext))
      promise.resolve(result)
    } catch (error: Exception) {
      promise.reject("DINGTALK_SDK_START_FAILED", error.message, error)
    }
  }

  @ReactMethod
  fun consumePendingResult(promise: Promise) {
    try {
      promise.resolve(DingTalkAuthStore.consume(reactApplicationContext))
    } catch (error: Exception) {
      promise.reject("DINGTALK_SDK_CONSUME_FAILED", error.message, error)
    }
  }
}
