# 可选的动画计算模块

适合代码镜头。模块只返回姿态、运动参数或局部绘制能力。轮廓、表演、材质、角色结构和摄影由创作者决定。用户有更适合的原创方法时优先采用。库不要求安装第三方依赖。

## 按镜头难点选择

| 看到的问题 | 可用机制 | 在画面中核实 |
|---|---|---|
| 人在滑，腿在原地摆 | pose 的 runCycle / walkCycle | 用角色真实路程驱动，落脚期间脚底相对地面不滑 |
| 递物像贴纸飘入 | pose 的 reach / twoBone | 肩带动袖口，手腕与握点一致，交接时物体不跳 |
| 表情像开关 | pose 的 expression | 视线、眉眼、嘴角分别响应事件，留出反应时间 |
| 衣摆与身体一起僵停 | motion 的 trail / follow | 根部固定，末端延迟收势 |
| 镜头追赶、碰撞失真 | scene 的 cameraAt / collide | 世界坐标先相遇，再统一投影，接触帧前后方向正确 |

若案例中有更合适的做法，按[案例指南](visual-cases.md)查对应动作源码。辨认控制量、时间关系和成立条件，迁移到本片比例与时长。设计说明只能帮助判断适用边界，不能替代代码核对。

## 接入

从 Skill 的 animation-library/ 仅复制所需 .mjs 到项目 assets/motion/，同名冲突时保留原文件并选择新目录。scene.mjs 依赖同目录的 motion.mjs。镜头使用相对路径导入，禁止运行时引用 Skill 绝对路径。保持 OpenFilm 原生的一镜一页和 frame(t)，不要另起循环。以下示意中 drawCharacter 由该片自行实现。

```js
import {runCycle,expression} from './assets/motion/pose.mjs';
import {ease,trail} from './assets/motion/motion.mjs';
// 在 frame(t) 中，场景坐标，向右为正，y 向下。
const distance = 740 * ease(t / 3);
const p = runCycle({distance,origin:90,ground:980,leg:100,stride:185});
const face = expression(t,{blinks:[.7,2.2],look:.6});
const ribbon = trail(p.shoulder,u=>Math.PI+.15*Math.sin(u*12),t);
drawCharacter(p,face,ribbon);
```

- **pose.mjs** 的 walkCycle、runCycle 以路程驱动步相。leg 为髋到地面的伸直腿长，stride 是同一只脚两次落地之间的路程。origin 是起始横坐标。返回 hip、shoulder、head，left/right 各有 knee、foot、contact、footAngle、elbow、hand。按远侧肢体、躯干、近侧肢体分层绘制。foot 为接触点，鞋底应对齐地面。角度以弧度给出，朝左时镜像整套局部坐标。
- 时间、镜头和角色共享同一位移曲线。停下不再循环摆腿；步态函数仅描述运动周期，勿把腾空帧冻结成站姿。选择合适的落地相位进入单独收势，保留支撑脚，将另一脚放平并用 twoBone 重算膝盖。近景动作须单独设计，不能把测试骨架当成片角色。
- **twoBone(root,target,a,b,side)** 返回 joint、end、reachable。保持肘膝弯曲侧，目标过远时移动肩或髋。expression 根据眨眼时刻和表演参数返回眼睛开度、视线、眉毛与嘴角参数，不自动决定情绪。
- **motion.mjs** 的 ease、spring、follow 用于进度、衰减弹性与延迟。trail 返回定长点链，可绘制发带、披风边缘或绳索，属于运动近似。drop 为平面落地与反弹，project 为相机和视差投影。
- **scene.mjs** 的 cameraAt 在有序关键帧间采样，collide 计算指定接触瞬间的两圆无摩擦速度响应，particles 使用固定种子，contactShadow 绘制接触阴影。碰撞检测、复杂布料和遮挡需另行设计。
- **paperGrain(ctx,size,seed)** 在小型离屏 Canvas 写入固定颗粒，初始化一次后作为纹理平铺。按作品选择混合模式与强度，不覆盖需清晰阅读的细节。
- 输入只由 t 与固定参数决定。不要读取上一帧的姿态。实际画面按 [关键镜头验证](visual-review.md) 检查。


## 递物示例

仅需 pose.mjs。下面的函数可直接在镜头模块中调用，t 为镜头秒数。示例线段用于校对，正式画面用角色自己的袖口、手型和道具替换。

```js
import {reach} from './assets/motion/pose.mjs';
function offer(ctx,t){
  const p=reach(t,{shoulder:{x:100,y:100},from:{x:130,y:180},to:{x:228,y:128},
    upper:64,lower:60,lean:{x:18,y:4},start:.4,lead:.15,duration:1,arc:-12});
  ctx.save();
  ctx.lineWidth=12;
  ctx.lineCap='round';
  ctx.beginPath();
  ctx.moveTo(p.shoulder.x,p.shoulder.y);
  ctx.lineTo(p.elbow.x,p.elbow.y);
  ctx.lineTo(p.wrist.x,p.wrist.y);
  ctx.stroke();
  ctx.translate(p.wrist.x,p.wrist.y);
  ctx.rotate(-.25*p.progress);
  ctx.fillRect(0,-5,26,10);
  ctx.restore();
  return p;
}
```

from、to 为腕点，upper、lower 为臂长。lead 令肩提前启动，lean 是肩位移，用同一位移带动胸廓。arc 负值向上，side 取 ±1 控制肘弯方向。道具按手掌局部握点绘制。逐帧留意 reachable，超出范围时腕点会被限制，调整站位或前倾量，别把道具画在够不到的 target。此函数只计算伸手，不会自动松手或接物。
