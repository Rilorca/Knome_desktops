/*
    SPDX-License-Identifier: GPL-2.0-or-later
*/

const dedicatedMap = new Map();
const trackedWindows = new Set();

function isFeatureEnabled() {
    if (typeof readConfig === "function") {
        return readConfig("Enabled", true) !== false;
    }
    return true;
}

function isGenericAppClass(cls) {
    return /^steam_app_\d+$/i.test(cls) || /^(wine|gamescope|steam_proton)$/i.test(cls) || /\.exe$/i.test(cls);
}

function formatAppName(window) {
    const cls = (window.resourceClass || window.resourceName || "").trim();
    const caption = (window.caption || "").trim();
    if (caption && (!cls || isGenericAppClass(cls))) {
        return caption.length > 30 ? caption.slice(0, 30).trim() : caption;
    }

    let raw = cls || caption || "Fullscreen";
    if (raw.includes(".")) {
        const parts = raw.split(".").filter(Boolean);
        if (parts.length > 0) {
            raw = parts[parts.length - 1];
        }
    }
    raw = raw.replace(/[-_]+/g, " ").trim();
    if (!raw) {
        return "Fullscreen";
    }
    const formatted = raw.replace(/\b\w/g, (ch) => ch.toUpperCase());
    return formatted.length > 30 ? formatted.slice(0, 30).trim() : formatted;
}

function isEligibleWindow(window) {
    if (!window || !window.normalWindow || window.skipPager || window.onAllDesktops) {
        return false;
    }
    if (workspace.screenOrder && workspace.screenOrder.length > 0 && window.output) {
        return window.output === workspace.screenOrder[0];
    }
    return true;
}

function isDesktopEmpty(desktop, ignoreWindow) {
    return !workspace.windowList().some((w) =>
        w !== ignoreWindow &&
        w.normalWindow &&
        !w.skipPager &&
        !w.onAllDesktops &&
        w.desktops &&
        w.desktops.includes(desktop)
    );
}

function enterFullscreen(window) {
    if (!isFeatureEnabled() || !isEligibleWindow(window) || dedicatedMap.has(window)) {
        return;
    }
    const originalDesktops = window.desktops ? window.desktops.slice() : [];
    const appName = formatAppName(window);

    // If window is already the sole window on a non-first desktop (e.g. after script reload), reuse & rename it
    if (originalDesktops.length === 1) {
        const curDesk = originalDesktops[0];
        if (workspace.desktops.indexOf(curDesk) > 0 && isDesktopEmpty(curDesk, window)) {
            curDesk.name = appName;
            dedicatedMap.set(window, { desktop: curDesk, originalDesktops: [workspace.desktops[0]] });
            return;
        }
    }

    const insertIndex = workspace.desktops.length;
    workspace.createDesktop(insertIndex, appName);
    const newDesktop = workspace.desktops[insertIndex] || workspace.desktops[workspace.desktops.length - 1];
    if (!newDesktop) {
        return;
    }

    dedicatedMap.set(window, { desktop: newDesktop, originalDesktops });
    window.desktops = [newDesktop];
    workspace.currentDesktop = newDesktop;
}

function leaveFullscreen(window, isClosing) {
    const entry = dedicatedMap.get(window);
    if (!entry) {
        return;
    }
    dedicatedMap.delete(window);

    const existingDesktops = workspace.desktops;
    const validOriginals = entry.originalDesktops.filter((d) => existingDesktops.includes(d));
    const fallbackDesktop = validOriginals.length > 0
        ? validOriginals[0]
        : (existingDesktops.find((d) => d !== entry.desktop) || existingDesktops[0]);

    if (!isClosing && fallbackDesktop) {
        window.desktops = validOriginals.length > 0 ? validOriginals : [fallbackDesktop];
        workspace.currentDesktop = window.desktops[0];
    } else if (isClosing && workspace.currentDesktop === entry.desktop && fallbackDesktop) {
        workspace.currentDesktop = fallbackDesktop;
    }

    if (workspace.desktops.length > 1 && workspace.desktops.includes(entry.desktop) && isDesktopEmpty(entry.desktop, window)) {
        workspace.removeDesktop(entry.desktop);
    }
}

function onFullScreenChanged(window) {
    if (window.fullScreen) {
        enterFullscreen(window);
    } else {
        leaveFullscreen(window, false);
    }
}

function trackWindow(window) {
    if (!window || trackedWindows.has(window)) {
        return;
    }
    trackedWindows.add(window);
    if (window.fullScreenChanged) {
        window.fullScreenChanged.connect(() => onFullScreenChanged(window));
    }
    if (window.captionChanged) {
        window.captionChanged.connect(() => {
            const entry = dedicatedMap.get(window);
            const cls = (window.resourceClass || window.resourceName || "").trim();
            if (entry && entry.desktop && (!cls || isGenericAppClass(cls))) {
                const updatedName = formatAppName(window);
                if (updatedName && entry.desktop.name !== updatedName) {
                    entry.desktop.name = updatedName;
                }
            }
        });
    }
    if (window.closed) {
        window.closed.connect(() => {
            trackedWindows.delete(window);
            leaveFullscreen(window, true);
        });
    }
    if (window.fullScreen) {
        enterFullscreen(window);
    }
}

function main() {
    workspace.windowList().forEach(trackWindow);
    workspace.windowAdded.connect(trackWindow);
}

if (typeof workspace !== "undefined") {
    main();
}
