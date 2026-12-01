import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / "fullscreenworkspaces"
MAIN_JS = SCRIPT_DIR / "contents/code/main.js"


def test_fullscreen_workspaces_metadata_and_config():
    meta = json.loads((SCRIPT_DIR / "metadata.json").read_text())
    assert meta["KPackageStructure"] == "KWin/Script"
    assert meta["KPlugin"]["Id"] == "fullscreenworkspaces"

    main_xml = (SCRIPT_DIR / "contents/config/main.xml").read_text()
    assert '<entry name="Enabled" type="Bool">' in main_xml
    assert "<default>true</default>" in main_xml

    config_ui = (SCRIPT_DIR / "contents/ui/config.ui").read_text()
    assert 'name="kcfg_Enabled"' in config_ui


def test_fullscreen_workspaces_behavior_with_node():
    js_harness = f"""
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

function makeSignal() {{
    const listeners = [];
    return {{
        connect(fn) {{ listeners.push(fn); }},
        emit(...args) {{ listeners.forEach((fn) => fn(...args)); }},
    }};
}}

function createEnv(enabled = true) {{
    const d1 = {{ name: "Escritorio 1" }};
    const d2 = {{ name: "Escritorio 2" }};
    const primaryScreen = {{ name: "DP-2" }};
    const secondaryScreen = {{ name: "DP-1" }};
    const windows = [];

    const workspace = {{
        desktops: [d1, d2],
        currentDesktop: d1,
        screenOrder: [primaryScreen, secondaryScreen],
        windowAdded: makeSignal(),
        windowList() {{ return windows.slice(); }},
        createDesktop(pos, name) {{
            this.desktops.splice(pos, 0, {{ name }});
        }},
        removeDesktop(d) {{
            const idx = this.desktops.indexOf(d);
            if (idx !== -1) this.desktops.splice(idx, 1);
        }},
    }};

    function makeWindow(opts) {{
        const w = {{
            normalWindow: true,
            skipPager: false,
            onAllDesktops: false,
            output: primaryScreen,
            desktops: [d1],
            fullScreen: false,
            resourceClass: "app",
            resourceName: "app",
            caption: "App",
            fullScreenChanged: makeSignal(),
            captionChanged: makeSignal(),
            closed: makeSignal(),
            ...opts,
        }};
        windows.push(w);
        return w;
    }}

    const sandbox = {{
        workspace,
        readConfig: (key, defVal) => (key === "Enabled" ? enabled : defVal),
        Set, Map,
    }};
    vm.createContext(sandbox);
    vm.runInContext(fs.readFileSync({str(MAIN_JS)!r}, "utf8"), sandbox);
    return {{ workspace, d1, d2, primaryScreen, secondaryScreen, makeWindow, windows }};
}}

// 1. Entering fullscreen moves each app to its own dedicated named desktop
{{
    const env = createEnv(true);
    const ff = env.makeWindow({{ resourceClass: "firefox", desktops: [env.d1] }});
    env.workspace.windowAdded.emit(ff);
    ff.fullScreen = true;
    ff.fullScreenChanged.emit();

    assert.strictEqual(env.workspace.desktops.length, 3);
    const ffDesktop = env.workspace.desktops[2];
    assert.strictEqual(ffDesktop.name, "Firefox");
    assert.strictEqual(ff.desktops.length, 1);
    assert.strictEqual(ff.desktops[0], ffDesktop);
    assert.strictEqual(env.workspace.currentDesktop, ffDesktop);

    // Second fullscreen app gets its own separate dedicated desktop
    const vlc = env.makeWindow({{ resourceClass: "org.videolan.vlc", desktops: [env.d1] }});
    env.workspace.windowAdded.emit(vlc);
    vlc.fullScreen = true;
    vlc.fullScreenChanged.emit();

    assert.strictEqual(env.workspace.desktops.length, 4);
    const vlcDesktop = env.workspace.desktops[3];
    assert.strictEqual(vlcDesktop.name, "Vlc");
    assert.strictEqual(vlc.desktops.length, 1);
    assert.strictEqual(vlc.desktops[0], vlcDesktop);
    assert.strictEqual(env.workspace.currentDesktop, vlcDesktop);

    // Exiting fullscreen restores Firefox to its original desktop and removes its dedicated desktop
    ff.fullScreen = false;
    ff.fullScreenChanged.emit();
    assert.strictEqual(ff.desktops.length, 1);
    assert.strictEqual(ff.desktops[0], env.d1);
    assert.strictEqual(env.workspace.currentDesktop, env.d1);
    assert.strictEqual(env.workspace.desktops.includes(ffDesktop), false);
    assert.strictEqual(env.workspace.desktops.length, 3);

    // Closing VLC removes its dedicated desktop and switches back
    env.workspace.currentDesktop = vlcDesktop;
    const idx = env.windows.indexOf(vlc);
    env.windows.splice(idx, 1);
    vlc.closed.emit();
    assert.strictEqual(env.workspace.desktops.includes(vlcDesktop), false);
    assert.strictEqual(env.workspace.desktops.length, 2);
    assert.strictEqual(env.workspace.currentDesktop, env.d1);
}}

// 2. Steam/Proton/Wine wrapper classes use window caption (including late captionChanged)
{{
    const env = createEnv(true);
    const ow = env.makeWindow({{ resourceClass: "steam_app_2357570", resourceName: "steam_app_2357570", caption: "Overwatch", desktops: [env.d1] }});
    env.workspace.windowAdded.emit(ow);
    ow.fullScreen = true;
    ow.fullScreenChanged.emit();
    assert.strictEqual(env.workspace.desktops.length, 3);
    assert.strictEqual(env.workspace.desktops[2].name, "Overwatch");

    // Game opens fullscreen with empty caption first, then sets title "R.E.P.O." via captionChanged
    const repo = env.makeWindow({{ resourceClass: "steam_app_3241660", resourceName: "steam_app_3241660", caption: "", desktops: [env.d1] }});
    env.workspace.windowAdded.emit(repo);
    repo.fullScreen = true;
    repo.fullScreenChanged.emit();
    assert.strictEqual(env.workspace.desktops[3].name, "Steam App 3241660");
    repo.caption = "R.E.P.O.";
    repo.captionChanged.emit();
    assert.strictEqual(env.workspace.desktops[3].name, "R.E.P.O.");
}}

// 3. Windows on secondary screen / onAllDesktops are ignored
{{
    const env = createEnv(true);
    const sec = env.makeWindow({{ resourceClass: "mpv", output: env.secondaryScreen, onAllDesktops: true }});
    env.workspace.windowAdded.emit(sec);
    sec.fullScreen = true;
    sec.fullScreenChanged.emit();
    assert.strictEqual(env.workspace.desktops.length, 2);
}}

// 3. Option Enabled=false disables dedicated fullscreen desktops
{{
    const env = createEnv(false);
    const game = env.makeWindow({{ resourceClass: "steam", desktops: [env.d1] }});
    env.workspace.windowAdded.emit(game);
    game.fullScreen = true;
    game.fullScreenChanged.emit();
    assert.strictEqual(env.workspace.desktops.length, 2);
    assert.strictEqual(game.desktops.length, 1);
    assert.strictEqual(game.desktops[0], env.d1);
}}

console.log("ALL_JS_TESTS_PASSED");
"""
    node_bin = shutil.which("node") or str(pathlib.Path.home() / ".gemini/antigravity/bin/node")
    proc = subprocess.run(
        [node_bin, "-e", js_harness],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "ALL_JS_TESTS_PASSED" in proc.stdout


if __name__ == "__main__":
    test_fullscreen_workspaces_metadata_and_config()
    test_fullscreen_workspaces_behavior_with_node()
    print("PASSED: test_fullscreen_workspaces")
