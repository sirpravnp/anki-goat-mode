# Theme settings

The easy way is **Tools > Theme settings**.

Changes show the next time a screen is drawn. Restart Anki after changing `font`, `sidebar` or adding font files.

| Setting | What it does |
|---|---|
| `name` | Added to each greeting. Leave empty for none. |
| `greetings` | One is picked per visit. `{time}` becomes "Good morning" and so on. `[]` removes the greeting and mascot. |
| `main_decks` | Deck names for the home screen, for example `["AnKing"]`. Others go under "Other decks". `[]` shows all top-level decks. |
| `font` | A CSS font list. Use an installed font or one from `user_files/fonts`. |
| `grain` | `true` for the grainy background, `false` for flat. |
| `colors` | `dark` and `light` palettes, plus the mascot's three colors. |
| `sidebar` | Buttons and their order: home, add, browse, deep, stats, mcp, theme, sync. `[]` keeps Anki's top bar. `mcp` only shows with the AnkiMCP add-on. |
| `sidebar_position` | `left`, `right`, `top` or `bottom`. |
| `mascot` | `elephant`, `tiger`, `panda`, `fox`, `frog`, `penguin`, `owl`, `rabbit`, or `custom` for your own file. |
| `icon` | Anki's Dock and app icon: `mascot` (follows your mascot), a mascot name, `custom` (`user_files/icon.png`) or `anki` for the original. |
| `popup_every` | The mascot reports your answers every N cards. `0` turns it off. |
| `deep_claude` | `true` lets deep review ask Claude for related cards. Needs [Claude Code](https://claude.com/claude-code) signed in, and sends card text to Anthropic. |
| `hide` | CSS selectors for things from other add-ons you want hidden. |

## Your own fonts, mascot and icons

Put files in the add-on's `user_files` folder, which updates keep:

- `user_files/fonts/MyFont.ttf` (also `MyFont-Bold.ttf`, `-Medium`, `-Italic`, `-BoldItalic`), then set
  `"font": "MyFont, sans-serif"`
- `user_files/mascot.svg`
- `user_files/icons/add.svg` (or any other button name)

Icons should use `currentColor`. For the mascot to move, give parts the classes used in the files in `mascots/`.
