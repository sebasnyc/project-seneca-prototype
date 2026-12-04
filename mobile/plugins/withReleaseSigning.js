// Signs `assembleRelease` with the keystore CI writes from repo secrets.
// Without SENECA_UPLOAD_STORE_FILE the release build keeps Expo's debug signing (test builds only).
const { withAppBuildGradle } = require('expo/config-plugins');

const BLOCK = `
    signingConfigs {
        senecaRelease {
            if (System.getenv('SENECA_UPLOAD_STORE_FILE')) {
                storeFile file(System.getenv('SENECA_UPLOAD_STORE_FILE'))
                storePassword System.getenv('SENECA_UPLOAD_STORE_PASSWORD')
                keyAlias System.getenv('SENECA_UPLOAD_KEY_ALIAS')
                keyPassword System.getenv('SENECA_UPLOAD_KEY_PASSWORD')
            }
        }
    }
`;

module.exports = function withReleaseSigning(config) {
  return withAppBuildGradle(config, cfg => {
    let g = cfg.modResults.contents;
    if (g.includes('senecaRelease')) return cfg;
    g = g.replace(/android\s*\{/, m => `${m}${BLOCK}`);
    g = g.replace(/(buildTypes\s*\{[\s\S]*?release\s*\{[\s\S]*?)signingConfig signingConfigs\.debug/,
      `$1signingConfig System.getenv('SENECA_UPLOAD_STORE_FILE') ? signingConfigs.senecaRelease : signingConfigs.debug`);
    cfg.modResults.contents = g;
    return cfg;
  });
};
