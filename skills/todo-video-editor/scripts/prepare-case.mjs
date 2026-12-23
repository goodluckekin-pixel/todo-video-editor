// Offline adapter for the bundled Explainer Video 4.0.0 cases.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const library=fileURLToPath(new URL('../visual-cases/',import.meta.url));
const bundle=path.join(library,'explainer');
const folder='explainer-v4';

export function adapt(html,aspect) {
  if(!['9:16','16:9'].includes(aspect)) throw Error('Expected 9:16 or 16:9');
  if(!html.includes('/core/runtime/stage.js') || !/<html\b/i.test(html))
    throw Error('Not an ExplainerStage demo');
  const base='./'+folder+'/';
  return html.replace(/<html\b/i,'<html data-aspect="'+aspect+'"')
    .replaceAll('/core/runtime/stage.js',base+'bridge.js')
    .replaceAll('/core/runtime/',base+'runtime/')
    .replaceAll('/node_modules/three/build/',base+'vendor/')
    .replaceAll('/node_modules/three/examples/jsm/',base+'vendor/jsm/')
    .replace(/new (\w+)\.WebGLRenderer\(/g,'filmRenderer($1.WebGLRenderer,')
    .replace(/<script type="module">/,m=>m+'\nimport {filmRenderer} from "'+base+'bridge.js";');
}

export function prepareRuntime(project) {
  const dest=path.resolve(project,folder);
  fs.mkdirSync(project,{recursive:true});
  if(fs.existsSync(dest)){
    if(!fs.lstatSync(dest).isDirectory()) throw Error('Invalid runtime path');
    for(const name of fs.readdirSync(bundle,{recursive:true})){
      const src=path.join(bundle,name);
      if(fs.statSync(src).isFile() && !fs.readFileSync(src).equals(fs.readFileSync(path.join(dest,name))))
        throw Error('Runtime differs: '+name);
    }
  }else copyDir(bundle,dest);
  return dest;
}

// Windows: fs.cpSync() into %TEMP% can fail with EIO/Access denied under some
// filesystem filters. Plain mkdir + copyFileSync per file is equivalent and
// stable; dest is guaranteed not to exist here (see the branch above).
function copyDir(src,dst){
  fs.mkdirSync(dst,{recursive:false});
  for(const name of fs.readdirSync(src)){
    const s=path.join(src,name),d=path.join(dst,name);
    if(fs.statSync(s).isDirectory()) copyDir(s,d);
    else fs.copyFileSync(s,d);
  }
}

export function prepare(id,project,aspect='9:16') {
  if(!/^[a-z0-9_-]+$/.test(id)) throw Error('Invalid case ID');
  const entry=JSON.parse(fs.readFileSync(path.join(library,'INDEX.json'))).cases.find(c=>c.id===id);
  if(!entry) throw Error('Unknown case: '+id);
  if(entry.thirdPartyAssets) throw Error('Check external asset rights and paths first: '+entry.thirdPartyAssets);
  const html=adapt(fs.readFileSync(path.join(library,'cases',id,'demo/index.html'),'utf8'),aspect);
  const page=path.resolve(project,id+'.html');
  if(fs.existsSync(page)) throw Error('Page already exists: '+page);
  prepareRuntime(project);
  fs.writeFileSync(page,html,{flag:'wx'});
  return page;
}

if(process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [id,project,aspect]=process.argv.slice(2);
  if(!id || !project) throw Error('Usage: node scripts/prepare-case.mjs ID|--runtime PROJECT [9:16|16:9]');
  console.log(id==='--runtime' ? prepareRuntime(project) : prepare(id,project,aspect));
}
