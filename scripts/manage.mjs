import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { resolve } from "node:path";

function findPython() {
  const candidates = [
    resolve(".venv/Scripts/python.exe"),
    resolve(".venv/bin/python"),
    "python3",
    "python",
  ];
  for (const candidate of candidates) {
    if (candidate.includes("/") || candidate.includes("\\")) {
      if (existsSync(candidate)) return candidate;
    } else {
      const probe = spawnSync(candidate, ["--version"], { stdio: "ignore" });
      if (probe.status === 0) return candidate;
    }
  }
  throw new Error("Python interpreter not found.");
}

function runManage(args) {
  const py = findPython();
  const res = spawnSync(py, ["manage.py", ...args], { stdio: "inherit" });
  if (res.status !== 0) {
    process.exit(res.status ?? 1);
  }
}

const cmd = process.argv[2];
if (cmd === "build") {
  runManage(["check"]);
  runManage(["migrate", "--noinput"]);
  runManage(["collectstatic", "--noinput"]);
} else if (cmd === "start") {
  const port = process.env.PORT || process.env.APP_PORT || "8000";
  runManage(["runserver", `127.0.0.1:${port}`, "--noreload"]);
} else {
  console.error("Usage: node scripts/manage.mjs <build|start>");
  process.exit(1);
}
