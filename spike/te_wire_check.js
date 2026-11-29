// Throwaway spike: does Firefox put `TE: trailers` on the wire for every fetch() it makes, or only on some?
//
// Firefox's developer tools (and so a HAR) showed `TE` on 74 of 83 Instagram requests. That may be a recording
// gap rather than what was sent. An echo server sees what was really sent, so this asks one.
//
// It makes no Instagram request and uses no cookie of yours. It sends 48 small same-origin fetches to
// https://tls.peet.ws/api/all, the same kind of request the Instagram web app makes (Sec-Fetch-Mode: cors,
// Sec-Fetch-Site: same-origin), and counts how many arrived with `te: trailers`.
//
// How to run, in the same Firefox:
//   1. Open https://tls.peet.ws/ in a new tab and let it load. It must be THIS tab: the script uses addresses
//      relative to the page, and stops with a message if the tab is on another site.
//   2. Press F12 and open the Console tab.
//   3. Paste this whole file at the prompt and press Enter. (If Firefox shows a warning about pasting, type
//      `allow pasting` and press Enter first. If that gives a SyntaxError, your Firefox does not block pasting
//      and you can ignore it.)
//   4. Right away a black box appears in the top-left corner of the page and says "TE_WIRE_CHECK started". It
//      shows progress, and after about 40 seconds a line starting "TE_WIRE_CHECK result". Paste that line back to
//      the chat. It has only counts. If the box says "TE_WIRE_CHECK failed", paste that line instead. The same
//      lines go to the console too, but the box does not depend on the console's filters or on it being cleared.
//      Messages about Tailwind or the page's own scripts in the console come from the page, not from this script.
(async () => {
  const box = document.createElement('pre');
  box.style.cssText = 'position:fixed;top:8px;left:8px;z-index:2147483647;margin:0;padding:10px;max-width:90vw;' +
    'background:#000;color:#0f0;font:12px monospace;white-space:pre-wrap;user-select:text;border:1px solid #0f0';
  document.body.appendChild(box);
  const say = (line) => {
    console.log(line);
    box.textContent += line + '\n';
  };
  if (location.hostname !== 'tls.peet.ws') {
    say('TE_WIRE_CHECK failed: this tab is ' + location.hostname + ', open https://tls.peet.ws/ and run it there');
    return;
  }
  say('TE_WIRE_CHECK started on ' + location.hostname + ', about 40 seconds');
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  let done = 0;
  const probe = async () => {
    const response = await fetch('/api/all?probe=' + Math.random(), { headers: { 'X-Probe': '1' } });
    const data = await response.json();
    const frames = (data.http2 && data.http2.sent_frames) || [];
    const sent = [...frames].reverse().find((frame) => frame.headers);
    const headers = sent ? sent.headers.map((line) => line.toLowerCase()) : [];
    if (++done % 10 === 0) say('TE_WIRE_CHECK progress ' + done + ' of 48');
    return { http: data.http_version, hasTE: headers.some((line) => line.startsWith('te:')), seen: headers.length > 0 };
  };

  try {
    const results = { sequential: [], concurrent: [] };
    for (let i = 0; i < 30; i++) {
      results.sequential.push(await probe());
      await wait(400);
    }
    for (let batch = 0; batch < 3; batch++) {
      results.concurrent.push(...(await Promise.all(Array.from({ length: 6 }, probe))));
      await wait(1500);
    }

    const summarise = (list) => ({
      requests: list.length,
      withTE: list.filter((r) => r.hasTE).length,
      headersNotSeen: list.filter((r) => !r.seen).length,
      http: [...new Set(list.map((r) => r.http))].join(','),
    });
    say('TE_WIRE_CHECK result ' + JSON.stringify({ sequential: summarise(results.sequential), concurrent: summarise(results.concurrent) }));
  } catch (error) {
    say('TE_WIRE_CHECK failed after ' + done + ' requests: ' + error);
  }
})();
