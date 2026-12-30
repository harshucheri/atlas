#!/bin/sh
# Report identifiers app.js uses that nothing declares.
#
# The fault of 30 December: the city renderer used `rail`, nothing declared it in that
# scope, and every city page threw ReferenceError while the build passed and the front
# page opened. This runs eslint's no-undef over app.js, which is the rule that names it,
# with the browser globals the file is allowed to use. It needs no config file and no
# network: everything it uses is the global eslint install and the list below.
set -e
cd "$(dirname "$0")/.." || exit 1
TARGET="${1:-app.js}"
G=""
for name in window document console location history navigator localStorage sessionStorage \
  fetch Promise Map Set WeakMap WeakSet JSON Math Date Object Array String Number Boolean \
  RegExp Error TypeError RangeError SyntaxError Symbol BigInt Intl URL URLSearchParams \
  FormData Blob File FileReader Image Audio Request Response Headers HTMLElement Element \
  Node NodeList HTMLCollection DocumentFragment ShadowRoot Event CustomEvent EventTarget \
  MutationObserver IntersectionObserver ResizeObserver MediaQueryList DOMParser XMLSerializer \
  requestAnimationFrame cancelAnimationFrame requestIdleCallback cancelIdleCallback \
  setTimeout clearTimeout setInterval clearInterval queueMicrotask crypto performance \
  structuredClone parseInt parseFloat isNaN isFinite encodeURIComponent decodeURIComponent \
  encodeURI decodeURI matchMedia getComputedStyle alert confirm prompt Notification WebSocket \
  XMLHttpRequest AbortController AbortSignal TextEncoder TextDecoder atob btoa scrollTo \
  scrollBy open close indexedDB caches serviceWorker screen devicePixelRatio innerWidth \
  innerHeight scrollY scrollX self top frames chrome browser clipboard CSS; do
  G="$G --global $name"
done
# shellcheck disable=SC2086
eslint --no-config-lookup --rule '{"no-undef":"error"}' \
  --parser-options '{"ecmaVersion":2022,"sourceType":"script"}' $G "$TARGET"
echo "$TARGET: every identifier it uses is declared in the scope that uses it"
