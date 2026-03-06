const fs = require('fs');
const path = require('path');
const babel = require('@babel/core');

const projectRoot = path.resolve(__dirname, '..');
const targets = [
  path.join(projectRoot, 'App.js'),
  path.join(projectRoot, 'src'),
];

function collectFiles(targetPath) {
  if (!fs.existsSync(targetPath)) {
    return [];
  }

  const stat = fs.statSync(targetPath);
  if (stat.isFile()) {
    return /\.(js|jsx)$/.test(targetPath) ? [targetPath] : [];
  }

  return fs.readdirSync(targetPath).flatMap((name) => {
    const child = path.join(targetPath, name);
    return collectFiles(child);
  });
}

function lintFile(filePath) {
  babel.transformFileSync(filePath, {
    babelrc: false,
    configFile: false,
    presets: [require.resolve('babel-preset-expo')],
    plugins: [require.resolve('react-native-reanimated/plugin')],
    filename: filePath,
  });
}

function main() {
  const files = targets.flatMap(collectFiles);
  const errors = [];

  for (const file of files) {
    try {
      lintFile(file);
    } catch (error) {
      errors.push({
        file,
        message: error.message,
      });
    }
  }

  if (errors.length > 0) {
    for (const error of errors) {
      console.error(`${path.relative(projectRoot, error.file)}\n${error.message}\n`);
    }
    process.exit(1);
  }

  console.log(`Syntax check passed for ${files.length} files.`);
}

main();
