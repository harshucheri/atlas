# After a deploy, open the app, do not trust the build

A build that passes and a front page that opens is not evidence that a screen works. On
30 December a change to app.js made every city page throw, the build passed, the front
page opened, and the fault was live for fifty minutes until a city page was opened by
hand and the console read.

So after every deploy that touches app.js, in the browser, on the live site:

1. the cities list (`#/`) renders cards, not an empty shell;
2. a city page (`#/city/<slug>`) renders its rows - pick one that existed before the
   change and, when a city was just created, that one too;
3. a place page (`#/p/<slug>/<i>`) opens from a row and its menu or hours section draws;
4. the build stamp in the corner is the stamp the build wrote, not the previous one;
5. if any screen shows "That screen could not be drawn", the sentence under it names the
   error - read it and treat it as a code fault, because that is what it now says.

A screen that fails is a blocker for the next deploy, not something to check later.
