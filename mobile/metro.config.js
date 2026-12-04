// Monorepo: let Metro see packages/core (a file: dependency symlinked into node_modules).
const { getDefaultConfig } = require('expo/metro-config');
const path = require('path');

const root = path.resolve(__dirname, '..');
const config = getDefaultConfig(__dirname);
config.watchFolders = [path.join(root, 'packages')];
config.resolver.nodeModulesPaths = [path.join(__dirname, 'node_modules'), path.join(root, 'packages/core/node_modules')];
config.resolver.unstable_enableSymlinks = true;
module.exports = config;
