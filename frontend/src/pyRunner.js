/* global importScripts, loadPyodide */

function workerMain() {
  importScripts("https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js");
  let pyPromise = null;
  const getPy = () => {
    pyPromise = pyPromise || loadPyodide({ indexURL: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/" });
    return pyPromise;
  };
  const PY = [
    "import json",
    "ns = {}",
    "exec(user_code, ns)",
    "f = ns[fn_name]",
    "res = []",
    "for t in json.loads(tests_json):",
    "    try:",
    "        got = f(*t['args'])",
    "        res.append(json.loads(json.dumps(got)) == t['expected'])",
    "    except Exception:",
    "        res.append(False)",
    "json.dumps(res)",
  ].join("\n");

  self.onmessage = async (e) => {
    try {
      const py = await getPy();
      if (e.data.init) {
        self.postMessage({ ready: true });
        return;
      }
      py.globals.set("user_code", e.data.code);
      py.globals.set("fn_name", e.data.fn);
      py.globals.set("tests_json", JSON.stringify(e.data.tests));
      const out = py.runPython(PY);
      self.postMessage({ ok: true, results: JSON.parse(out) });
    } catch (err) {
      const lines = String(err && err.message ? err.message : err).trim().split("\n");
      self.postMessage({ ok: false, error: lines.slice(-2).join(" ") });
    }
  };
}

let worker = null;

function getWorker() {
  if (!worker) {
    const url = URL.createObjectURL(new Blob(["(" + workerMain.toString() + ")()"], { type: "text/javascript" }));
    worker = new Worker(url);
  }
  return worker;
}

export function warmUp() {
  getWorker().postMessage({ init: true });
}

export function runPython(code, fn, tests, timeoutMs = 30000) {
  return new Promise((resolve, reject) => {
    const w = getWorker();
    const timer = setTimeout(() => {
      w.terminate();
      worker = null;
      reject(new Error("Timed out. Check for an infinite loop, or your internet connection while Python loads."));
    }, timeoutMs);
    w.onmessage = (e) => {
      if (e.data.ready) return;
      clearTimeout(timer);
      if (e.data.ok) resolve(e.data.results);
      else reject(new Error(e.data.error));
    };
    w.postMessage({ code, fn, tests });
  });
}