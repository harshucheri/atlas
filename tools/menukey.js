/* The menu key, JavaScript half. Same function as tools/menukey.py, and the two
   are checked against each other over every row by tests/menu_key_check.py.

   A menu file is named for the row's identity, not its position, so deleting a
   row cannot move a menu onto another venue. The row carries no place_id field;
   what it carries is a link, which is what the app already uses as a row's
   identity elsewhere (rowLinkKey, photoKeys). The key comes off the link:

     p-<google place id>   query_place_id= / place_id:
     d-<district slug>     district.in/dining/<city>/<venue>
     z-<zomato slug>       zomato.com/<city>/<venue>
     o-<fold>-<hash8>      anything else, hash over the whole fold

   If this and the Python side drift by one character the app 404s on every
   menu, which is why the check exists. */

const MENU_PID = /(?:query_)?place_id[:=]([A-Za-z0-9_-]+)/;
const MENU_DISTRICT = /district\.in\/dining\/[^/?#]+\/([^/?#]+)/i;
const MENU_ZOMATO = /zomato\.com\/[^/?#]+\/([^/?#]+)/i;

function menuFold(s) {
  return String(s == null ? '' : s).trim()
    .replace(/^https?:\/\//i, '')
    .split('#')[0].split('?')[0]
    .replace(/\/+$/, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function menuHash8(s) {
  let x = 2166136261;
  for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); }
  return (x >>> 0).toString(16).padStart(8, '0');
}

function menuKey(row) {
  const link = String((row && row.link) || '').trim();
  if (!link) return '';
  let m = MENU_PID.exec(link);
  if (m) return 'p-' + m[1].toLowerCase();
  m = MENU_DISTRICT.exec(link);
  if (m) return 'd-' + menuFold(m[1]);
  m = MENU_ZOMATO.exec(link);
  if (m) return 'z-' + menuFold(m[1]);
  const f = menuFold(link);
  if (!f) return '';
  if (f.length <= 60) return 'o-' + f;
  return 'o-' + f.slice(0, 60) + '-' + menuHash8(f);
}

/* Node runs this file to print the keys for a list of links; the page never
   takes this branch. */
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { menuKey: menuKey, menuFold: menuFold, menuHash8: menuHash8 };
}
