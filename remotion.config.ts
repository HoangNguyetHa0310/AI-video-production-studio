import { Config } from '@remotion/cli/config';

// Remotion 4.0.242 evaluates this config as CommonJS from the project root.
const runtime = (globalThis as { process?: { env?: Record<string, string | undefined>; cwd?: () => string } }).process;
const env = runtime?.env ?? {};
const projectRoot = runtime?.cwd?.() ?? '.';
const publicDir = env.PUBLIC_DIR || `${projectRoot}/projects`;
const chromeBin = env.CHROME_BIN;

Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(92);
Config.setOverwriteOutput(true);
Config.setPublicDir(publicDir);
if (chromeBin) Config.setBrowserExecutable(chromeBin);
