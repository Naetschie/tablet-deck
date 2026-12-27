"use strict";
/* Schiffs-Hologramm ohne Bibliothek (WebGL 1). SCHolo.create(canvas) -> { load(url), set(farbvariable, schaden 0-2), hit() }
   oder null ohne WebGL. Modell: siehe bridge/holo/convert.py. Gezeichnet wird nur bei Änderung, nie dauerhaft;
   Treffer (rotes Aufblitzen) und Schaden (kurze Störungen in Abständen) laufen mit höchstens 20 Bildern je Sekunde. */
(function () {
  var VS = "attribute vec3 p; attribute vec3 n; uniform mat4 m; uniform mat4 pr; uniform highp vec2 g; varying vec3 vn; varying vec3 vp;" +
    "void main(){ vec4 w = m * vec4(p,1.0);" +
    " w.x += g.x * (fract(sin(floor(w.y * 14.0) * 12.99 + g.y) * 437.5) - 0.5);" +   // Störung: Zeilen versetzt
    " vn = mat3(m) * n; vp = w.xyz; gl_Position = pr * w; }";
  // Fläche dunkel mit Streiflicht, Rand und Knicke hell, feine Zeilen: wirkt wie ein Hologramm
  var FS = "precision highp float; varying vec3 vn; varying vec3 vp; uniform vec3 c; uniform highp vec2 g;" +
    "void main(){ vec3 N = normalize(vn); float rim = pow(1.0 - abs(N.z), 2.0);" +
    " float lit = 0.2 + 0.62 * pow(max(dot(N, normalize(vec3(-0.75,0.55,0.35))), 0.0), 1.5);" +
    " float edge = EDGE; float scan = 0.9 + 0.1 * sin(vp.y * 70.0);" +
    " gl_FragColor = vec4(min(c * (lit + rim * 0.8 + edge * 0.7) * scan, vec3(1.0)), 0.95 - 3.5 * g.x * step(0.55, fract(vp.y * 5.0 + g.y))); }";
  function shader(gl) {   // ohne die Erweiterung fehlen nur die Kantenlinien
    return gl.getExtension("OES_standard_derivatives") ? "#extension GL_OES_standard_derivatives : enable\n" +
      FS.replace("EDGE", "smoothstep(0.25, 0.9, length(fwidth(N)))") : FS.replace("EDGE", "0.0");
  }

  var TILT = 1.1, TURN = 1.3, FOV = .6;   // steil von oben: am Umriss erkennt man jedes Schiff, von der Seite sind breite flache nur ein Klumpen; Nase links
  function mul(a, b) {   // spaltenweise, wie WebGL
    var o = new Float32Array(16);
    for (var i = 0; i < 4; i++) for (var j = 0; j < 4; j++)
      for (var k = 0; k < 4; k++) o[i * 4 + j] += a[k * 4 + j] * b[i * 4 + k];
    return o;
  }
  function rotY(r) { var c = Math.cos(r), s = Math.sin(r); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; }
  function rotX(r) { var c = Math.cos(r), s = Math.sin(r); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; }
  function persp(fov, asp, n, f) {
    var t = 1 / Math.tan(fov / 2);
    return new Float32Array([t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]);
  }
  function rgb(name) {   // Herstellerfarbe nur mit Hersteller-Look, sonst Akzent
    var css = getComputedStyle(document.documentElement);
    var m = /#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i.exec(css.getPropertyValue(name) || name === "--mk" && css.getPropertyValue("--ac"));
    return m ? [1, 2, 3].map(function (i) { return parseInt(m[i], 16) / 255; }) : [1, 1, 1];
  }

  // Datei -> {v: Lage+Normale verschränkt, i: Index}; die Normalen sind über die Nachbarflächen gemittelt
  function parse(ab) {
    var h = new Uint32Array(ab, 0, 2), nv = h[0], nt = h[1];
    if (!nv || !nt || ab.byteLength !== 8 + nv * 12 + nt * 12) throw new Error(T("Modell beschädigt"));
    var pos = new Float32Array(ab, 8, nv * 3), idx = new Uint32Array(ab, 8 + nv * 12, nt * 3);
    var out = new Float32Array(nv * 6), i, k;
    for (i = 0; i < nt * 3; i += 3) {
      var a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3;
      var ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
      var vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
      var n = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
      for (k = 0; k < 3; k++) { out[a * 2 + 3 + k] += n[k]; out[b * 2 + 3 + k] += n[k]; out[c * 2 + 3 + k] += n[k]; }
    }
    for (i = 0; i < nv; i++) {
      var o = i * 6, l = Math.sqrt(out[o + 3] * out[o + 3] + out[o + 4] * out[o + 4] + out[o + 5] * out[o + 5]) || 1;
      for (k = 0; k < 3; k++) { out[o + k] = pos[i * 3 + k]; out[o + 3 + k] /= l; }
    }
    // Ausdehnung und Mitte im Bild, damit kleine wie lange Schiffe den Platz füllen
    var view = mul(rotX(TILT), rotY(TURN)), lo = [1e9, 1e9], hi = [-1e9, -1e9];
    for (i = 0; i < nv * 3; i += 3) for (k = 0; k < 2; k++) {
      var w = view[k] * pos[i] + view[4 + k] * pos[i + 1] + view[8 + k] * pos[i + 2];
      lo[k] = Math.min(lo[k], w); hi[k] = Math.max(hi[k], w);
    }
    return { v: out, i: idx, ex: (hi[0] - lo[0]) / 2, ey: (hi[1] - lo[1]) / 2, cx: (hi[0] + lo[0]) / 2, cy: (hi[1] + lo[1]) / 2 };
  }

  function create(canvas) {
    var gl = canvas.getContext("webgl", { alpha: true, antialias: true, premultipliedAlpha: false });
    if (!gl || !gl.getExtension("OES_element_index_uint")) return null;
    var L = null, mesh = null, color = [1, 1, 1], colorName = "", shown = false, lookT = 0, queued = false, seq = 0;
    var hitAt = -1e9, glitchEnd = 0, damage = 0, fxT = 0, HIT_MS = 700;

    function setup() {
      gl.getExtension("OES_element_index_uint");   // nach einem Kontextverlust erneut nötig
      var pg = gl.createProgram();
      [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, shader(gl)]].forEach(function (x) {
        var s = gl.createShader(x[0]); gl.shaderSource(s, x[1]); gl.compileShader(s); gl.attachShader(pg, s);
      });
      gl.linkProgram(pg);
      if (!gl.getProgramParameter(pg, gl.LINK_STATUS)) return false;   // schlägt auch bei Shader-Fehlern fehl
      gl.useProgram(pg);
      L = { p: gl.getAttribLocation(pg, "p"), n: gl.getAttribLocation(pg, "n"), m: gl.getUniformLocation(pg, "m"),
        pr: gl.getUniformLocation(pg, "pr"), c: gl.getUniformLocation(pg, "c"), g: gl.getUniformLocation(pg, "g"), vb: gl.createBuffer(), ib: gl.createBuffer() };
      gl.enable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindBuffer(gl.ARRAY_BUFFER, L.vb); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, L.ib);
      gl.enableVertexAttribArray(L.p); gl.vertexAttribPointer(L.p, 3, gl.FLOAT, false, 24, 0);
      gl.enableVertexAttribArray(L.n); gl.vertexAttribPointer(L.n, 3, gl.FLOAT, false, 24, 12);
      return true;
    }
    function upload() {
      gl.bufferData(gl.ARRAY_BUFFER, mesh.v, gl.STATIC_DRAW);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.i, gl.STATIC_DRAW);
    }
    function draw() {
      queued = false;
      if (!mesh || gl.isContextLost()) return;
      var r = canvas.getBoundingClientRect(), q = 2 * (window.devicePixelRatio || 1);   // doppelt fein: die Kontur ist klein
      var w = Math.round(r.width * q), h = Math.round(r.height * q);
      if (!w || !h) return;                        // Spalte gerade ausgeblendet (zu Fuß)
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.viewport(0, 0, w, h);
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      // Abstand passend zur Größe; das Schiff steht fest (Neigen mit dem Flug war im Kampf zu unruhig)
      var d = .3 + 1.02 * Math.max(mesh.ex / (w / h), mesh.ey * 1.12) / Math.tan(FOV / 2);
      var far = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -mesh.cx, -mesh.cy, -d, 1];
      gl.uniformMatrix4fv(L.m, false, mul(far, mul(rotX(TILT), rotY(TURN))));
      gl.uniformMatrix4fv(L.pr, false, persp(FOV, w / h, .1, 20));
      var now = performance.now(), f = Math.max(0, 1 - (now - hitAt) / HIT_MS), bad = f ? rgb("--bad") : color;
      gl.uniform3fv(L.c, color.map(function (x, i) { return (x + (bad[i] - x) * Math.min(1, f * 1.6)) * (1 + f); }));
      gl.uniform2f(L.g, now < glitchEnd ? .16 : 0, now % 97);
      gl.drawElements(gl.TRIANGLES, mesh.i.length, gl.UNSIGNED_INT, 0);
    }
    function look() {
      clearTimeout(lookT); lookT = 0;
      var c = rgb(colorName), now = canvas.offsetWidth > 0;
      if (c.join() === color.join() && now === shown) return;
      color = c; shown = now;
      redraw();
    }
    function redraw() { if (!queued) { queued = true; requestAnimationFrame(draw); } }

    // Effekte: solange etwas läuft alle 50 ms ein Bild, sonst schläft alles bis zur nächsten Störung
    function fx() {
      clearTimeout(fxT);
      var now = performance.now(), on = now - hitAt < HIT_MS || now < glitchEnd;
      redraw();
      if (on) fxT = setTimeout(fx, 50);
      else if (damage) fxT = setTimeout(function idle() {
        if (document.hidden || !canvas.offsetWidth) fxT = setTimeout(idle, 3000);   // unsichtbar: nichts zeichnen
        else glitch(120 + Math.random() * 200);
      }, (damage > 1 ? 700 : 2500) * (1 + Math.random()));
    }
    function glitch(ms) { glitchEnd = Math.max(glitchEnd, performance.now() + ms); fx(); }

    if (!setup()) return null;
    canvas.addEventListener("webglcontextlost", function (e) { e.preventDefault(); });
    canvas.addEventListener("webglcontextrestored", function () { if (setup() && mesh) { upload(); redraw(); } });
    window.addEventListener("resize", redraw);
    return {
      load: function (url) {
        var me = ++seq;
        return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function (ab) {
          if (me !== seq) return;                  // inzwischen anderes Schiff
          mesh = parse(ab);
          if (!gl.isContextLost()) { upload(); redraw(); }
        });
      },
      hit: function () { hitAt = performance.now(); glitch(250); },
      // kommt mit jedem Telemetriewert; Farbe und Sichtbarkeit abzufragen kostet eine Stilberechnung, deshalb gebündelt
      set: function (name, dmg) {
        if ((dmg || 0) !== damage) { damage = dmg || 0; fx(); }
        if (name !== colorName) { colorName = name; look(); }
        else if (!lookT) lookT = setTimeout(look, 200);
      }
    };
  }
  window.SCHolo = { create: create };
})();
