# Anki Goat Mode

A configurable look for Anki desktop: your colors, fonts, icons, button layout and eight pixel animal mascots.

- Home screen with a greeting, progress bar, time estimate and main decks
- Side bar in place of the top and bottom buttons
- Mascot that sleeps, wakes and celebrates, and reports your answers every N cards
- Light and dark, reduced motion respected
- Deep review: press **Deep** (Ctrl+Shift+D) on a card you miss to park it, then study the parked cards together

## Deep review

While studying, **Deep** records the card as Again and buries it. Press **Start** on the home screen to
see the list in Browse, add or remove cards, then review them in a filtered deck called "Deep Review".
Every card in that final list counts as failed today, and suspended ones you added are unsuspended.

Optional: tick **Ask Claude for related cards** in Theme settings to have look-alike cards suggested.
It needs Claude Code signed in on your computer and sends card text to Anthropic.
- Your mascot, or a picture you pick, as Anki's Dock and app icon

## Install

Quit Anki, then from this folder (macOS):

```bash
cp -R addon "$HOME/Library/Application Support/Anki2/addons21/anki_goat_mode"
```

On Windows copy `addon` to `%APPDATA%\Anki2\addons21\anki_goat_mode`; on Linux to
`~/.local/share/Anki2/addons21/anki_goat_mode`. To share it as a file instead:

```bash
cd addon && zip -r ../anki_goat_mode.ankiaddon . -x '*__pycache__*' 'meta.json' 'user_files/*'
```

Don't run it alongside another add-on that restyles the same screens.

## Make it yours

In Anki: **Tools > Theme settings**. Color pickers, font and position menus, and a list of
buttons to tick and reorder. [addon/config.md](addon/config.md) describes each value, including
`hide`, which is only in the text file (`meta.json`). Your own fonts, mascot and icons go in `user_files/`.

Removing it: first set **App icon** to **Anki's own**, then delete the add-on in Anki.

## Good to know

- Tested on macOS with Anki 26.5. Windows and Linux are untested.
- On a Mac the icon is also set on the Anki app file; elsewhere only the window icon changes.
  macOS may ask you to allow Anki under Privacy & Security > App Management.
- A big Anki update can change its screens and break parts of the styling.
- Pinned decks and the light/dark choice are saved in your collection.
- Hidden items from other add-ons (Speed Focus, AMBOSS) are listed in the `hide` setting.

## Check

```bash
python3 tests/test.py
```
