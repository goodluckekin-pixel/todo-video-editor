import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { findPython } from "../skills/todo-video-editor/scripts/python.mjs";

const script = fileURLToPath(new URL("./build_workbuddy.py", import.meta.url));
const result = spawnSync(findPython(), ["-X", "utf8", "-B", script, ...process.argv.slice(2)],
  { stdio: "inherit", windowsHide: true });
if (result.error) throw result.error;
process.exitCode = result.status ?? 1;
