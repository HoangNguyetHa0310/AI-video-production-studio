import { Config } from '@remotion/cli/config';

const env = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env ?? {};
const projectRoot = new URL('./', import.meta.url).pathname;
const publicDir = env.PUBLIC_DIR || `${projectRoot}projects`;
const chromeBin = env.CHROME_BIN;

Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(92);
Config.setOverwriteOutput(true);
Config.setPublicDir(publicDir);
if (chromeBin) Config.setBrowserExecutable(chromeBin);
