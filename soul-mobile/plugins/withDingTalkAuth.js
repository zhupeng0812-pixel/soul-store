const fs = require('fs');
const path = require('path');
const {
  AndroidConfig,
  createRunOncePlugin,
  withAndroidManifest,
  withAppBuildGradle,
  withDangerousMod,
  withMainApplication,
} = require('@expo/config-plugins');
const { mergeContents } = require('@expo/config-plugins/build/utils/generateCode');

const PLUGIN_NAME = 'with-dingtalk-auth';
const PLUGIN_VERSION = '1.0.0';
const DINGTALK_PACKAGE_NAME = 'com.alibaba.android.rimet';
const DINGTALK_DEPENDENCY = 'implementation("com.alibaba.android:ddopenauth:1.5.0.11")';
const DINGTALK_ACTIVITY_NAME = '.ddauth.DDAuthActivity';
const TEMPLATE_ROOT = path.join(__dirname, 'dingtalk-auth', 'android-src');

function addDingTalkDependency(config) {
  return withAppBuildGradle(config, (mod) => {
    mod.modResults.contents = mergeContents({
      src: mod.modResults.contents,
      newSrc: DINGTALK_DEPENDENCY,
      tag: `${PLUGIN_NAME}-dependency`,
      anchor: /implementation\("com\.facebook\.react:react-android"\)/,
      offset: 1,
      comment: '//',
    }).contents;
    return mod;
  });
}

function addDingTalkManifest(config) {
  return withAndroidManifest(config, (mod) => {
    const manifest = mod.modResults.manifest;
    if (!manifest.queries || manifest.queries.length === 0) {
      manifest.queries = [{}];
    }
    const queryBlock = manifest.queries[0];
    queryBlock.package = queryBlock.package || [];
    const hasPackageQuery = queryBlock.package.some(
      (entry) => entry.$['android:name'] === DINGTALK_PACKAGE_NAME,
    );
    if (!hasPackageQuery) {
      queryBlock.package.push({
        $: {
          'android:name': DINGTALK_PACKAGE_NAME,
        },
      });
    }

    const mainApplication = AndroidConfig.Manifest.getMainApplicationOrThrow(mod.modResults);
    mainApplication.activity = mainApplication.activity || [];
    const hasCallbackActivity = mainApplication.activity.some(
      (entry) => entry.$['android:name'] === DINGTALK_ACTIVITY_NAME,
    );
    if (!hasCallbackActivity) {
      mainApplication.activity.push({
        $: {
          'android:name': DINGTALK_ACTIVITY_NAME,
          'android:exported': 'true',
          'android:launchMode': 'singleTask',
          'android:noHistory': 'true',
          'android:theme': '@android:style/Theme.Translucent.NoTitleBar',
        },
      });
    }

    return mod;
  });
}

function addDingTalkMainApplication(config) {
  return withMainApplication(config, (mod) => {
    const importMerge = mergeContents({
      src: mod.modResults.contents,
      newSrc: 'import com.soulstore.mobile.dingtalk.DingTalkAuthPackage',
      tag: `${PLUGIN_NAME}-main-application-import`,
      anchor: /^import expo\.modules\.ApplicationLifecycleDispatcher/m,
      offset: 0,
      comment: '//',
    });
    const packageMerge = mergeContents({
      src: importMerge.contents,
      newSrc: '              add(DingTalkAuthPackage())',
      tag: `${PLUGIN_NAME}-main-application-package`,
      anchor: /PackageList\(this\)\.packages\.apply \{/,
      offset: 1,
      comment: '//',
    });
    mod.modResults.contents = packageMerge.contents;
    return mod;
  });
}

function addDingTalkProguard(config) {
  return withDangerousMod(config, [
    'android',
    async (mod) => {
      const proguardPath = path.join(mod.modRequest.platformProjectRoot, 'app', 'proguard-rules.pro');
      const current = fs.readFileSync(proguardPath, 'utf8');
      const next = mergeContents({
        src: current,
        newSrc: [
          '-keep class com.android.dingtalk.openauth.** { *; }',
          '-keep class com.soulstore.mobile.ddauth.** { *; }',
          '-dontwarn com.android.dingtalk.openauth.**',
        ].join('\n'),
        tag: `${PLUGIN_NAME}-proguard`,
        anchor: /^# Add any project specific keep options here:/m,
        offset: 0,
        comment: '#',
      }).contents;
      fs.writeFileSync(proguardPath, next);
      return mod;
    },
  ]);
}

function copyFileIfChanged(sourcePath, targetPath) {
  const source = fs.readFileSync(sourcePath, 'utf8');
  const current = fs.existsSync(targetPath) ? fs.readFileSync(targetPath, 'utf8') : null;
  if (current === source) {
    return;
  }
  fs.mkdirSync(path.dirname(targetPath), { recursive: true });
  fs.writeFileSync(targetPath, source);
}

function copyDingTalkSources(config) {
  return withDangerousMod(config, [
    'android',
    async (mod) => {
      const javaRoot = path.join(
        mod.modRequest.platformProjectRoot,
        'app',
        'src',
        'main',
        'java',
        'com',
        'soulstore',
        'mobile',
      );
      const copies = [
        ['dingtalk/DingTalkAuthModule.kt', path.join(javaRoot, 'dingtalk', 'DingTalkAuthModule.kt')],
        ['dingtalk/DingTalkAuthPackage.kt', path.join(javaRoot, 'dingtalk', 'DingTalkAuthPackage.kt')],
        ['dingtalk/DingTalkAuthStore.kt', path.join(javaRoot, 'dingtalk', 'DingTalkAuthStore.kt')],
        ['ddauth/DDAuthActivity.kt', path.join(javaRoot, 'ddauth', 'DDAuthActivity.kt')],
      ];

      copies.forEach(([relativeSource, target]) => {
        copyFileIfChanged(path.join(TEMPLATE_ROOT, relativeSource), target);
      });

      return mod;
    },
  ]);
}

const withDingTalkAuth = (config) => {
  config = addDingTalkDependency(config);
  config = addDingTalkManifest(config);
  config = addDingTalkMainApplication(config);
  config = addDingTalkProguard(config);
  config = copyDingTalkSources(config);
  return config;
};

module.exports = createRunOncePlugin(withDingTalkAuth, PLUGIN_NAME, PLUGIN_VERSION);
