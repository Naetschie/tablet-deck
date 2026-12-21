"use strict";
/* Schiffs-Hologramm ohne Bibliothek (WebGL 1). SCHolo.create(canvas) -> { load(url), set(steigwinkel, farbvariable) }
   oder null ohne WebGL. Modell: siehe bridge/holo/convert.py. Gezeichnet wird nur bei Änderung, nie dauerhaft. */
(function () {
  var VS = "attribute vec3 p; attribute vec3 n; uniform mat4 m; uniform mat4 pr; varying vec3 vn; varying vec3 vp;" +
    "void main(){ vec4 w = m * vec4(p,1.0); vn = mat3(m) * n; vp = w.xyz; gl_Position = pr * w; }";
  // Rand hell, Fläche dunkel, feine Zeilen: wirkt wie ein Hologramm
  var FS = "precision mediump float; varying vec3 vn; varying vec3 vp; uniform vec3 c;" +
    "void main(){ vec3 N = normalize(vn); float rim = pow(1.0 - abs(N.z), 1.6);" +
    " float lit = 0.35 + 0.55 * max(dot(N, normalize(vec3(0.3,-0.8,-0.5))), 0.0);" +
    " float scan = 0.88 + 0.12 * sin(vp.y * 70.0);" +
    " gl_FragColor = vec4(min(c * (lit + rim * 1.3) * scan, vec3(1.0)), 0.92); }";

  var TILT = .32, TURN = 1.15, FOV = .6;   // schräg von oben, Nase links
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
  function rgb(name) {
    var m = /#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i.exec(getComputedStyle(document.documentElement).getPropertyValue(name));
    return m ? [1, 2, 3].map(function (i) { return parseInt(m[i], 16) / 255; }) : [1, 1, 1];
  }

  // Datei -> {v: Lage+Normale verschränkt, i: Index}; die Normalen sind über die Nachbarflächen gemittelt
  function parse(ab) {
    var h = new Uint32Array(ab, 0, 2), nv = h[0], nt = h[1];
    if (!nv || !nt || ab.byteLength !== 8 + nv * 12 + nt * 12) throw new Error("Modell beschädigt");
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
    // Ausdehnung im Bild (waagerechte Lage), damit kleine wie lange Schiffe den Platz füllen
    var view = mul(rotX(TILT), rotY(TURN)), ex = 0, ey = 0;
    for (i = 0; i < nv * 3; i += 3) {
      ex = Math.max(ex, Math.abs(view[0] * pos[i] + view[4] * pos[i + 1] + view[8] * pos[i + 2]));
      ey = Math.max(ey, Math.abs(view[1] * pos[i] + view[5] * pos[i + 1] + view[9] * pos[i + 2]));
    }
    return { v: out, i: idx, ex: ex, ey: ey };
  }

  function create(canvas) {
    var gl = canvas.getContext("webgl", { alpha: true, antialias: true, premultipliedAlpha: false });
    if (!gl || !gl.getExtension("OES_element_index_uint")) return null;
    var L = null, mesh = null, pitch = 0, color = [1, 1, 1], queued = false, seq = 0;

    function setup() {
      gl.getExtension("OES_element_index_uint");   // nach einem Kontextverlust erneut nötig
      var pg = gl.createProgram();
      [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]].forEach(function (x) {
        var s = gl.createShader(x[0]); gl.shaderSource(s, x[1]); gl.compileShader(s); gl.attachShader(pg, s);
      });
      gl.linkProgram(pg);
      if (!gl.getProgramParameter(pg, gl.LINK_STATUS)) return false;   // schlägt auch bei Shader-Fehlern fehl
      gl.useProgram(pg);
      L = { p: gl.getAttribLocation(pg, "p"), n: gl.getAttribLocation(pg, "n"), m: gl.getUniformLocation(pg, "m"),
        pr: gl.getUniformLocation(pg, "pr"), c: gl.getUniformLocation(pg, "c"), vb: gl.createBuffer(), ib: gl.createBuffer() };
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
      // Abstand passend zur Größe, etwas Luft fürs Kippen; der Steigwinkel dreht um die Querachse
      var d = .2 + 1.04 * Math.max(mesh.ex / (w / h), mesh.ey * 1.25) / Math.tan(FOV / 2);
      var far = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, -d, 1];
      gl.uniformMatrix4fv(L.m, false, mul(far, mul(rotX(TILT), mul(rotY(TURN), rotX(pitch)))));
      gl.uniformMatrix4fv(L.pr, false, persp(FOV, w / h, .1, 20));
      gl.uniform3fv(L.c, color);
      gl.drawElements(gl.TRIANGLES, mesh.i.length, gl.UNSIGNED_INT, 0);
    }
    function redraw() { if (!queued) { queued = true; requestAnimationFrame(draw); } }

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
      set: function (p, name) {
        var c = rgb(name), shown = canvas.offsetWidth > 0;
        if (Math.abs(p - pitch) < .01 && c.join() === color.join() && shown === this.shown) return;
        pitch = p; color = c; this.shown = shown;
        redraw();
      }
    };
  }
  window.SCHolo = { create: create };
})();
