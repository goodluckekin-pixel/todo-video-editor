#!/usr/bin/env node
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

import { findPython } from '../skills/todo-video-editor/scripts/python.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const SKILL_SRC = path.join(ROOT, 'skills', 'todo-video-editor');
const PKG = JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf8'));

function parseArgs(argv) {
  const command = argv[0] || 'install';
  const options = { project: '.', fix: true };
  for (let i = 1; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--no-fix') options.fix = false;
    else if (a === '--target') {
      options.target = argv[++i];
      if (!['agents', 'workbuddy', 'openfilm', 'all'].includes(options.target)) {
        throw new Error('--target needs agents, workbuddy, openfilm or all');
      }
    } else if (a === '--project') {
      if (i + 1 >= argv.length) throw new Error('--project needs a folder');
      options.project = argv[++i];
    } else if (a === '--help' || a === '-h') options.help = true;
    else throw new Error(`unknown option: ${a}`);
  }
  return { command, options };
}

function installTargets(target) {
  const home = os.homedir();
  const openfilmHome = process.env.OPENFILM_HOME || path.join(home, '.openfilm');
  const targets = [
    path.join(home, '.workbuddy', 'skills', 'todo-video-editor'),
    path.join(openfilmHome, 'skills-installed', 'todo-video-editor'),
  ];
  const agents = path.join(home, '.agents', 'skills', 'todo-video-editor');
  if (target === 'agents') return [agents];
  if (target === 'workbuddy') return [targets[0]];
  if (target === 'openfilm') return [targets[1]];
  if (target === 'all') targets.push(agents);
  const libraryDir = process.env.OPENFILM_LIBRARY_SKILLS_DIR
    || path.join(process.cwd(), 'packages', 'openfilm', 'library', 'skills', 'todo-video-editor');
  if (fs.existsSync(libraryDir)) targets.push(libraryDir);
  return [...new Set(targets.map((p) => path.resolve(p)))];
}

function copyDir(src, dst, filter) {
  fs.mkdirSync(dst, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const from = path.join(src, entry.name);
    if (!filter(from)) continue;
    const to = path.join(dst, entry.name);
    if (entry.isDirectory()) copyDir(from, to, filter);
    else if (entry.isFile()) fs.copyFileSync(from, to);
  }
}

function copySkill(targets) {
  const filter = (src) => {
    const name = path.basename(src);
    if (name === '__pycache__' || name === '.git') return false;
    if (name.startsWith('.backup-')) return false;
    if (name.endsWith('.pyc')) return false;
    return true;
  };
  for (const target of targets) {
    fs.mkdirSync(path.dirname(target), { recursive: true });
    copyDir(SKILL_SRC, target, filter);
    console.log(`installed: ${target}`);
  }
}

function runDoctor(targets, project) {
  const workbuddy = targets.find((p) => p.includes(`${path.sep}.workbuddy${path.sep}skills${path.sep}`));
  const script = path.join(workbuddy || targets[0], 'scripts', 'service.py');
  const python = findPython();
  const args = ['-X', 'utf8', script, 'doctor', '--fix', '--no-login'];
  if (project && project !== '.') args.push('--project', project);
  console.log(`$ ${python} ${args.join(' ')}`);
  const result = spawnSync(python, args, {
    stdio: 'inherit',
    env: { ...process.env, TODO_VIDEO_EDITOR_AUTO_UPDATE: '0',
      TODO_VIDEO_EDITOR_SINGLE_INSTALL: targets.length === 1 ? '1' : '0' },
  });
  return result.status == null ? 1 : result.status;
}

function printHelp() {
  console.log(`${PKG.name} ${PKG.version}`);
  console.log('');
  console.log('Usage:');
  console.log('  npx -y @chutuhao/todo-video-editor@latest install [--project <folder>] [--no-fix]');
  console.log('  npx -y @chutuhao/todo-video-editor@latest update  [--project <folder>] [--no-fix]');
  console.log('  npx -y @chutuhao/todo-video-editor@latest check');
  console.log('');
  console.log('install/update copy the bundled skill into WorkBuddy and OpenFilm skill folders.');
  console.log('Use --target agents|workbuddy|openfilm|all with install, update or check.');
  console.log('By default they then run doctor --fix --no-login.');
}

function main() {
  const { command, options } = parseArgs(process.argv.slice(2));
  if (options.help || command === 'help' || command === '--help') {
    printHelp();
    return 0;
  }

  const targets = installTargets(options.target);
  if (command === 'check') {
    console.log(`package: ${PKG.name} ${PKG.version}`);
    console.log(`skill source: ${SKILL_SRC}`);
    for (const target of targets) {
      const file = path.join(target, 'SKILL.md');
      const version = fs.existsSync(file)
        ? fs.readFileSync(file, 'utf8').match(/^version:\s*["']?([\d.]+)/m)?.[1] || 'unknown'
        : 'not installed';
      console.log('target: ' + target + ' (' + version + ')');
    }
    return 0;
  }

  if (command !== 'install' && command !== 'update') {
    throw new Error(`unknown command: ${command}`);
  }
  if (!fs.existsSync(path.join(SKILL_SRC, 'SKILL.md'))) {
    throw new Error(`bundled skill is missing: ${SKILL_SRC}`);
  }

  console.log(`${command}: @chutuhao/todo-video-editor ${PKG.version}`);
  copySkill(targets);
  console.log('\nSkill files installed. 以下为使用示例：');
  console.log(fs.readFileSync(path.join(SKILL_SRC, 'references', 'onboarding.md'), 'utf8'));
  if (!options.fix) {
    console.log('doctor skipped (--no-fix)');
    return 0;
  }
  const status = runDoctor(targets, options.project);
  if (status !== 0) {
    console.log('技能文件已安装，但环境或登录尚未完全就绪。请按 doctor 提示处理；查询项目和帮助无需登录。');
  }
  return status;
}

try {
  process.exit(main());
} catch (error) {
  console.error(`error: ${error.message}`);
  process.exit(2);
}
