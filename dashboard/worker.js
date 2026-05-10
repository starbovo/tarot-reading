// Tarot dashboard poll worker — runs on separate thread, survives background throttling
var lastHash = "";
var failCount = 0;

function poll() {
  fetch("/api/journal")
    .then(function (res) {
      if (!res.ok) throw new Error("status " + res.status);
      return res.text();
    })
    .then(function (text) {
      failCount = 0;
      var hash = String(text.length) + "_" + text.charCodeAt(0) + text.charCodeAt(text.length - 1);
      if (hash === lastHash) return;
      lastHash = hash;
      var entries = JSON.parse(text);
      postMessage({ type: "update", entries: entries });
    })
    .catch(function () {
      failCount++;
      if (failCount <= 3 || failCount % 10 === 0) {
        postMessage({ type: "error" });
      }
    });
}

setInterval(poll, 4000);
poll();
