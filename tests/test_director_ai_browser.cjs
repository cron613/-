// Pure command-engine conformance. This file does not launch/control a browser.
const fs = require("node:fs"),
  path = require("node:path"),
  vm = require("node:vm"),
  assert = require("node:assert/strict");
const root = path.resolve(__dirname, "..");
const fixture = JSON.parse(
  fs.readFileSync(path.join(root, "ai/conformance.json"), "utf8"),
);
const modelSource = fs.readFileSync(
  path.join(root, "screen-studio/model.js"),
  "utf8",
);
const core = fs
  .readFileSync(path.join(root, "screen-studio/director-ai.js"), "utf8")
  .split("async function syncAIState()")[0];
function engine() {
  const context = vm.createContext({
    crypto: require("node:crypto").webcrypto,
    TextEncoder,
    console,
  });
  vm.runInContext(
    `${modelSource}\nconst {SEED,DEFAULT,SCENES,RANGES,INT_KEYS,clone,normalize}=MiaScreenModel;let doc=clone(SEED),selected='prologue';const assets=new Map(),history=[];function checkpoint(){history.push(clone(doc));}function render(){};${core}`,
    context,
  );
  return vm.runInContext(
    "({apply:aiApply,inspect:aiInspect,undo:()=>{doc=history.pop();},historyCount:()=>history.length})",
    context,
  );
}
(async () => {
  for (const test of fixture.cases) {
    const api = engine(),
      out = await api.apply(test.request),
      expected = test.expected;
    assert.equal(out.ok, expected.ok, test.name);
    assert.equal(
      out.revision,
      expected.revision,
      test.name + " canonical revision",
    );
    if (out.ok) {
      assert.equal(out.applied, expected.applied, test.name);
      assert.equal(
        JSON.stringify(out.document),
        JSON.stringify(expected.document),
        test.name + " document",
      );
    } else
      assert.equal(out.error.code, expected.error.code, test.name + " error");
  }
  const api = engine();
  const before = await api.inspect();
  const req = {
    schema: "mia.screen-actions",
    version: 1,
    request_id: "retry",
    base_revision: before.revision,
    commands: [{ op: "set", scene: "lab", values: { text_size: 32 } }],
  };
  const a = await api.apply(req),
    b = await api.apply(req);
  assert.equal(a.ok, true);
  assert.equal(b.replayed, true);
  assert.equal(api.historyCount(), 1);
  const stale = await api.apply({ ...req, request_id: "other" });
  assert.equal(stale.error.code, "REVISION_CONFLICT");
  api.undo();
  assert.equal((await api.inspect()).document.scenes.lab.text_size, 26);
  console.log(
    fixture.cases.length +
      " Python/browser conformance cases passed; retry, revision and single-undo checks passed.",
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
