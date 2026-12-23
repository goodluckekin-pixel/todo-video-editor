// OpenFilm owns playback. Keep the upstream stage, camera and drawing API.
import { ExplainerStage as Stage } from './runtime/stage.js';
export * from './runtime/stage.js';

const contexts = new Set();
export function trackGL(gl) { if(gl) contexts.add(gl); }
const pixel = new Uint8Array(4);
export function filmRenderer(Renderer, options) {
  const renderer = new Renderer({...options, preserveDrawingBuffer:true});
  trackGL(renderer.getContext());
  return renderer;
}

export class ExplainerStage extends Stage {
  constructor(options={}) {
    super({...options, capture:true, aspect:document.documentElement.dataset.aspect});
  }
  start(draw) {
    super.start(draw);
    window.film = {
      duration:this.meta.duration,
      ready:document.fonts.ready,
      frame:t=>{
        this.seekTo(t);
        for(const gl of contexts)
          gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
      }
    };
  }
}
