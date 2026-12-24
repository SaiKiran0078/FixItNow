import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const footer = readFileSync(new URL("../src/components/Footer.jsx", import.meta.url), "utf8");
const app = readFileSync(new URL("../src/App.jsx", import.meta.url), "utf8");
const home = readFileSync(new URL("../src/pages/Home.jsx", import.meta.url), "utf8");
const install = readFileSync(new URL("../src/components/DownloadApp.jsx", import.meta.url), "utf8");
const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const manifest = JSON.parse(readFileSync(new URL("../public/manifest.webmanifest", import.meta.url), "utf8"));
const css = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("the install experience is mounted only on the Home page", () => {
  assert.match(home, /import DownloadApp from "\.\.\/components\/DownloadApp\.jsx"/);
  assert.match(home, /<DownloadApp\s*\/>/);
  assert.doesNotMatch(footer, /beforeinstallprompt|download-strip|InstallApp/);
  assert.match(app, /<Footer\s*\/>/);
  assert.match(install, /beforeinstallprompt/);
});

test("PWA install uses the native prompt when available and never claims fake store downloads", () => {
  assert.match(install, /event\.prompt\(\)/);
  assert.match(install, /appinstalled/);
  assert.match(install, /display-mode: standalone/);
  assert.doesNotMatch(install, /Google Play|App Store|Download APK|Download IPA/);
});

test("PWA manifest and Apple home-screen metadata are present", () => {
  assert.equal(manifest.display, "standalone");
  assert.ok(manifest.icons.some((icon) => icon.sizes === "192x192"));
  assert.ok(manifest.icons.some((icon) => icon.sizes === "512x512"));
  assert.match(html, /apple-mobile-web-app-capable/);
  assert.match(html, /apple-touch-icon/);
});

test("Home page has a compact install action and closing tagline; global footer has neither", () => {
  assert.match(css, /\.home-install-wrap\s*\{/);
  assert.match(css, /\.home-closing-quote\s*\{/);
  assert.match(install, /Install App/);
  assert.match(home, /From search to sorted/);
  assert.match(home, /how-step-number/);
  assert.match(home, /FixItNow<\/strong> · trusted help for your home/);
  assert.match(home, /Compare local professionals\. Book with confidence\./);
  assert.doesNotMatch(footer, /trusted help for your home|Compare local professionals/);
});
