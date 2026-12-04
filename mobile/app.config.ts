import type { ExpoConfig } from 'expo/config';

// Public values only. The Supabase anon key is public by design; row-level security and E2EE protect data.
const env = (k: string) => process.env[k] ?? '';
const iosClient = env('EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID');

const config: ExpoConfig = {
  name: 'Seneca',
  slug: 'seneca',
  scheme: 'seneca',
  version: '0.17.0',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'light',
  backgroundColor: '#F6F1E7',
  ios: {
    bundleIdentifier: 'com.sebasnyc.seneca',
    supportsTablet: true,
    infoPlist: { ITSAppUsesNonExemptEncryption: false },
  },
  android: {
    package: 'com.sebasnyc.seneca',
    versionCode: 17001,
    adaptiveIcon: {
      backgroundColor: '#F6F1E7',
      foregroundImage: './assets/android-icon-foreground.png',
      backgroundImage: './assets/android-icon-background.png',
      monochromeImage: './assets/android-icon-monochrome.png',
    },
    permissions: ['android.permission.POST_NOTIFICATIONS', 'android.permission.RECEIVE_BOOT_COMPLETED', 'android.permission.SCHEDULE_EXACT_ALARM'],
    blockedPermissions: ['android.permission.RECORD_AUDIO', 'android.permission.CAMERA', 'android.permission.READ_EXTERNAL_STORAGE', 'android.permission.WRITE_EXTERNAL_STORAGE'],
    predictiveBackGestureEnabled: false,
  },
  plugins: [
    'expo-router',
    'expo-sqlite',
    'expo-secure-store',
    'expo-background-task',
    ['expo-splash-screen', { image: './assets/splash-icon.png', backgroundColor: '#F6F1E7', imageWidth: 180 }],
    ['expo-notifications', { icon: './assets/notification-icon.png', color: '#B8892E' }],
    iosClient
      ? ['@react-native-google-signin/google-signin', { iosUrlScheme: `com.googleusercontent.apps.${iosClient.split('.')[0]}` }]
      : '@react-native-google-signin/google-signin',
    ['expo-build-properties', { android: { usesCleartextTraffic: false } }],
    './plugins/withReleaseSigning.js',
  ],
  experiments: { typedRoutes: false },
  extra: {
    supabaseUrl: env('EXPO_PUBLIC_SUPABASE_URL'),
    supabaseAnonKey: env('EXPO_PUBLIC_SUPABASE_ANON_KEY'),
    googleWebClientId: env('EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID'),
    googleIosClientId: iosClient,
  },
};

export default config;
