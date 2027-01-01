# Generate a panel automatically

**Automatic …** in the editor builds a panel from a template and your real key bindings.

![Dialog for generating a panel automatically](../../bilder/en/editor-automatisch.png)

1. **Bindings:** the hub finds the controls file of the game itself (game folder, Documents, AppData, Steam Cloud) and
   reports how many actions it has read. If it finds nothing, **Find bindings file (learning mode)** helps: change a key
   in the game and the hub recognizes the changed file. If the file is encrypted, the hub says so; then the keys of the
   template apply.
2. **Template:** choose a game template (which areas and actions) and select or deselect areas. Every template names its
   source.
3. **Get default keys from the web:** if there is no template, the hub looks for a controls page (e.g. Magic Game World,
   All Things How) or reads an address you paste and turns it into a template.
4. **Layout:** *Areas in a grid* (like the cockpit) or *Tiles* (simple, by group).
5. **Leave out joystick/HOTAS/gamepad** (optional): actions that are already on an input device do not go on the panel.
6. **Generate** shows a preview with a report, **Use as new panel** saves it.

Keys are never guessed: they come from your bindings, otherwise from the stated source of the template.
