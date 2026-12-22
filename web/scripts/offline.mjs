// Loaded before Vite and the app. This suite never starts a browser or a server.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import net from "node:net";
import dgram from "node:dgram";
import dns from "node:dns";
import child from "node:child_process";
import { syncBuiltinESMExports } from "node:module";

const root = process.env.MDLOGGER_OFFLINE_RUN;
assert(root && path.isAbsolute(root) && root === process.env.TEMP);
const owner = JSON.parse(fs.readFileSync(path.join(root, "owner.json"), "utf8"));
assert.equal(owner.root, root);
assert.equal(owner.id, path.basename(root));
assert.deepEqual(owner.endpoints, []);
assert.equal(process.env.VITE_SUPABASE_URL, "https://offline.invalid");
assert.equal(process.env.VITE_SUPABASE_ANON_KEY, "offline");
let checking = true;
function deny() {
    if (!checking) {
        fs.writeFileSync(path.join(root, "violation"), "");
        process.exitCode = 1;
    }
    throw new Error("Offline test boundary");
}
net.Socket.prototype.connect = deny;
net.Server.prototype.listen = deny;
dgram.createSocket = deny;
globalThis.fetch = deny;
for (const api of [dns, dns.promises]) {
    for (const key of Object.keys(api)) if (/^(lookup|resolve|reverse)/.test(key)) api[key] = deny;
}
for (const key of ["spawn", "spawnSync", "exec", "execFile", "execSync", "execFileSync", "fork"]) child[key] = deny;
syncBuiltinESMExports();
for (const host of ["192.0.2.1", "127.0.0.2"]) {
    assert.throws(() => net.connect(443, host), /Offline test boundary/);
}
checking = false;
fs.writeFileSync(path.join(root, "isolated"), owner.id, { flag: "wx" });
