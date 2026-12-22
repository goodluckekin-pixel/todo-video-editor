# 可选的动画计算模块

适合代码镜头。模块只返回姿态、运动参数或局部绘制能力。轮廓、表演、材质、角色结构和摄影由创作者决定。用户有更适合的原创方法时优先采用。库不要求安装第三方依赖。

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

