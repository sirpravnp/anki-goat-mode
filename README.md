# Anki Goat Mode

A configurable look for Anki desktop: your colors, fonts, icons, button layout and eight pixel animal mascots.

- Home screen with a greeting, progress bar, time estimate and main decks
- Side bar in place of the top and bottom buttons
- Mascot that sleeps, wakes and celebrates, and reports your answers every N cards
- Light and dark, reduced motion respected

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

Removing it: delete the add-on in Anki.

## Good to know

- Tested on macOS with Anki 26.5. Windows and Linux are untested.
- A big Anki update can change its screens and break parts of the styling.
- Pinned decks and the light/dark choice are saved in your collection.
- Hidden items from other add-ons (Speed Focus, AMBOSS) are listed in the `hide` setting.

## Check

```bash
python3 tests/test.py
```
