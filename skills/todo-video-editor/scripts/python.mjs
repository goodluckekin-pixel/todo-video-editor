// Shared by the npm installer and standalone skill. Never install Python here.
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

function probe(command, args = []) {
  const code = 'import sys; assert sys.version_info >= (3, 10); print(sys.executable)';
  const result = spawnSync(command, [...args, '-I', '-X', 'utf8', '-c', code],
    { encoding: 'utf8', timeout: 5000, windowsHide: true });
  return result.status === 0 ? result.stdout.trim() : null;
}

export function findPython() {
  const override = process.env.TODO_VIDEO_EDITOR_PYTHON;
  if (override) {
    const python = probe(override);
    if (python) return python;
    throw new Error('Invalid TODO_VIDEO_EDITOR_PYTHON (need Python 3.10+)');
  }
  const commands = process.platform === 'win32'
    ? [['python'], ['py', ['-3']], ['python3']] : [['python3'], ['python']];
  for (const args of commands) {
    const python = probe(...args);
    if (python) return python;
  }
  const uv = spawnSync('uv', ['python', 'find', '--offline', '--no-cache',
    '--no-python-downloads', '>=3.10'], { encoding: 'utf8', timeout: 8000, windowsHide: true });
  if (uv.status === 0) {
    const python = probe(uv.stdout.trim());
    if (python) return python;
  }
  throw new Error('Python 3.10+ unavailable. Set TODO_VIDEO_EDITOR_PYTHON to its executable.');
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  try {
    const [script, ...args] = process.argv.slice(2);
    if (!['service', 'preview', 'search_cases', 'art_direction'].includes(script)) throw new Error('Usage: node python.mjs service|preview|search_cases|art_direction ...');
    const file = fileURLToPath(new URL('./' + script + '.py', import.meta.url));
    const result = spawnSync(findPython(), ['-X', 'utf8', file, ...args], { stdio: 'inherit' });
    if (result.error) throw result.error;
    process.exitCode = result.status ?? 1;
  } catch (error) {
    console.error(error.message);
    process.exitCode = 2;
  }
}
