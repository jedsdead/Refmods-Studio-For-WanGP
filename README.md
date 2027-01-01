# Refmods Studio

Refmods, the MiniMax H3 Prompt Builder and the Showrunner Integration in one WanGP plugin, on one **Refmods Studio**
tab with a subtab for each.
The button at the right of each page's header opens it full screen; Esc goes back.

![The Prompt Builder](docs/images/prompt-builder.png)

![The Prompt Builder with Subjects folded: Insert, the writing boxes and the live preview](docs/images/prompt-builder-2.png)

- **Refmods**: no-training reference mods for MiniMax H3 (Ref2VA, FL2VA, FL2VA ControlNet, H3-Image, P-H3-Image)
  Flux 2 / Flux 3 and MAGI-2 Full. Compress a reference into a small `.safetensors` file once, then reuse it at any strength
  without re-encoding it every generation.
- **Prompt Builder**: builds MiniMax H3 prompts (T2VA, I2VA, FL2VA, L2VA, Ref2VA) from a form, inline under the
  prompt box and on its own subtab, with an optional panel that writes the prompt with WanGP's prompt enhancer and
  Deepy tools for H3 prompts.
- **Showrunner Integration**: RefMods on [Showrunner](#the-showrunner-integration)'s cast cards, applied to every shot
  that shows that cast member. Only when Showrunner is installed.

The Refmods half started as Refmods For Wan GP `0.38.1-fork.58`; its guide, for how mods work, is in [`docs/refmods.md`](docs/refmods.md).
The Prompt Builder replaces the MiniMax H3 Prompt Builder 4.x. That plugin's guide is kept in
[`docs/prompt-builder.md`](docs/prompt-builder.md) for the parts that still apply: the enhancer and the Deepy tools.

The screenshots use made-up mods and placeholder pictures.

## The Prompt Builder

Load your references on the Generator page as usual (start and end images, reference images, videos, audio) and arm
any mods in the Refmods panel. The **Prompt Builder** subtab reads them:

- **Mode** is picked from what's loaded, and the buttons override it. **Subject sections** writes a base mode
  (FL2VA with RefMods, say) in the reference layout.
- **What this generation sends** lists every label the pipeline will give, in its order. Click one to insert it
  where you were typing. Dashed means it's sent but not used in the prompt yet.
- **Subjects**: name and describe each one with the character creator, then say where its look comes from (a
  picture, a mod, or the description only) and its voice (an audio reference, a voice mod, or gender and tone). In
  Reference mode they write `subject_definitions` and `retention_analysis` in the bundled H3 guide's wording.
- **Insert**: Shot, Camera, Subject and Dialogue write the guide's notation at the cursor. The camera row composes the
  shot (framing, rig, lens, what's in frame) and the move; on Auto it cuts at a new shot and moves within one. Only **Time** writes a
  timestamp, so a line or a shot has one only where you put it.
- **Tags**: right-click one to swap it with another or remove it, here, in this box or everywhere (a subject goes
  with its tag). Type `!Name` for a subject; Tab completes it.
- **Line** extras: what they do as they speak, same voice as an earlier line, **Cut off** (`<cutoff>`) and a line
  that carries across the cut (`<scenetrans>`, with the next Shot writing the receiving half). **Text** writes
  readable on-screen text.
- **Scene** (in Insert, above Camera) writes one opening sentence into Style from the style, place, time, light,
  atmosphere, grade and camera or film. **Sound** and **Music** presets compose ambience, and instruments, tempo
  and dynamics. Every box can be typed in.
- **Draft** on Summary writes who, where and when, with the situation as far as the action shows it.
- **Subjects** folds away when it gets long: click its title.
- Tags are **coloured** in every box. The **Scratchpad** under Action is for trying wording; Commit puts it in Action.
- **Phrases** keeps wording you reuse: select text and press Ctrl+Enter to save it.
- **Switches** above the preview leave a section out without deleting it; the subject editor does the same for a
  subject's definition line and retention rows.
- **Enhance** on Action, Sound and Music asks the prompt enhancer set in Configuration to write that box.
- The **live preview** shows the finished prompt, with the checks under it (including the window length).
  **Insert into prompt** and **Append window** put it in the prompt box.
- **Send to Video Editor** (shown while the Video Editor plugin is loaded) adds the prompt to the editor's timeline
  as a block, a planned shot, with its length, the armed mods, the Generator page's reference pictures and audio,
  and the subjects as the editor's Cast (each with its own pictures, voice and mods).
  Nothing is generated until you do it there. **Mods to Video Editor** arms the armed mods on the editor's Generate
  page.
- **Library…** lists your saved prompts with search, stars and categories, and arms the packs a prompt used.
  **Load most recent** and **Load from file…** are beside it.

The builder reads the Generator page each time you open the Refmods Studio tab, so load your references and arm your mods first.
**Check the prompt box** checks whatever is in the Generator page's prompt box.

## The Refmods panel

On the Generator page, the **Refmods: MiniMax H3** panel arms mods for the next generation, one row per mod.
**Strength** changes how much detail a mod carries (above 1 sharpens). **Influence** changes how closely the model
follows it, much like a LoRA's weight: 100 is fully, lower is looser, so a motion mod can be followed loosely or
several mods blended. It works on picture and video mods. Untick **On** to leave a mod out without clearing its row.

The panel (and the **Refmods: Flux** panel) shows the **Arm page**, the same page as the **Arm** tab in Refmods
Studio: armed mods as cards grouped by pack, a picker for arming more, and the reference order with the label to write
for each mod. Studio and the panels always show the same armed mods.

![The Arm page in the Generator page's Refmods panel](docs/images/arm-panel.png)

- **+ Arm a mod** (or right-click anywhere) opens the picker: search, filters and recent mods. Tick several and
  **Arm**, or right-click one to arm it straight away.
- **Tag** on each card picks the label a mod gets: **Auto**, or any `<Picture N>`, `<Video N>` or `<Audio N>`, as in
  Classic controls (a soundtrack has its own **Sound tag**). References loaded on the Generator form come first and
  are counted: with your own video loaded, Auto makes a video mod `<Video 2>`. A tag past the last one in use, or one
  your own references hold, moves to the nearest free number when the video is made; the reference order shows the
  labels that will be used. Dragging a card onto another swaps their places; right-click a card to move it, turn
  it off or remove it.
- **Send as** (under **More** on a mod with several pictures, and in Classic controls): **separate pictures** (one
  `<Picture N>` each), **contact sheet** (tiled into one picture, one `<Picture N>`), **one video** (one `<Video N>`)
  or **one label, full size**: every picture stays a full-size reference of its own, and the text encoder sees them
  all under one `<Picture N>`. That last one is experimental; H3 wasn't trained with several pictures under one label.
- Picture and video mods with a saved soundtrack show **Its sound** on their card; while it's sent, and on audio
  mods, **Remove background** takes out music and noise (voices kept) for generations, without changing the mod
  (**No bg** in Classic controls).
- **WanGP's Prompt Enhancer** is told about the armed mods: their labels (after your own references), names and
  saved descriptions, so it can write them into the prompt. It can't see them, so a good description on each mod
  (Library, a mod's **Name and description**) helps.
- **Compress mods** (in the panel options) uses WanGP's reference compression on the mods: still and flat parts
  are left out for up to about twice as fast generation on MiniMax H3 Ref2VA. Step Skipping must be off.
- In Studio, drag Library cards onto the **Arm** tab, or right-click one in the Library, to arm it. The Arm tab
  switches between **MiniMax H3** and **Flux**.
- The older row controls are under **Classic controls**. **Settings → Generator page panels** chooses whether the
  panels show the new controls, the classic ones or both.

![The Arm tab in Refmods Studio](docs/images/arm.png)

![Arming mods from the picker](docs/images/arm-picker.png)

## MAGI-2 mods

For **MAGI-2 Full** (and its Q2 / Q1.5 models). A MAGI-2 mod keeps a character's reference pictures and each
picture's Wan 2.2 VAE latent: MAGI-2 still reads the pictures, but it skips encoding them every generation. The files
are the same as the ComfyUI [MAGI-2-RefMods](https://github.com/Hearmeman24/MAGI-2-RefMods) pack's, so mods move
between the two as they are. They live in `loras/refmods_plugin/magi2`.

- **Make one** on the Create page with **MAGI-2**: drop pictures or videos (a video gives pictures at its rate).
  **Full** keeps each picture as MAGI-2 would read it; **Compressed** shrinks it to a longest side, for fewer tokens
  and a looser likeness. Only the Wan 2.2 VAE is used, downloaded once if it's missing. An H3 picture or audio mod
  can be turned into one with **Convert to MAGI-2** in the Library, its soundtrack becoming the voice.
- **A voice** (2.1): add an audio file (trim it to pick 2 to 30 seconds), or tick **Use the clip's own sound** for a
  video's first 30 seconds. It's kept as MAGI-2's audio tokens, so it isn't encoded again. A mod can be a voice
  alone. Making one needs MAGI-2's audio codec, downloaded once if it's missing. The voice is an addition of this
  plugin: the ComfyUI pack still reads the mod's pictures, not its voice.
- **Arm them** on the Generator page's **Refmods: MAGI-2** panel (shown for MAGI-2 Full models), or the Arm tab's
  **MAGI-2** switch: up to 8 mods, each with a **Strength** (1 is the pictures as they are, lower softens them).
- **In the prompt**, your own reference pictures come first, then each mod's; voices come after your own audio
  references. Write `<name>` (the mod's name) for all of its pictures and its voice, or the labels the Arm page shows
  (`<Picture N>`, `<Audio N>` or MAGI-2's `ref_N`). MAGI-2 takes up to 50 reference pictures and 60 seconds of audio
  references in all. **Its voice** on the Arm page (**Voice** in Classic controls) leaves a mod's voice out.

The Cast and packs are for H3 mods only for now.

## Packs

A pack is a set of mods, each with a role: identity, clothing, reference sheet, pose and motion, background, style
or voice. Packs can mix anything. In the **Refmods: MiniMax H3** panel, pick a pack and **Add pack** to put its mods
into the rows, or **Replace all** to start from it. Mods switched off in the pack are left out unless **Include
switched-off mods** is ticked. Type a name and **Save as pack** to keep the rows. In the Prompt
Builder, **Draft from what's sent** turns a character pack into one subject, each mod providing what its role says. Your old
presets are listed as packs.

A pack can also hold a character: the fields of the Prompt Builder's character creator. In the Prompt Builder, pick a
pack and **Load pack**: the Refmods panel arms its mods (with their strengths and labels) and the builder fills in the
subject, with each mod as a look source or the voice. **Save as pack** does the reverse: it saves the selected
subject's character, its mods and what each provides. The **Packs** page can edit the character too.
For a single mod, choose **Arm a mod…** at the end of a subject's Source or Voice list: it arms the mod in the
Refmods panel and puts it in that slot.

![The Packs page](docs/images/packs.png)

## Cast

The **Cast** tab (beside Packs) sets up who each pack or mod is in a prompt, so the Arm page can write the prompt's
`subject_definitions`, the summary's task line and `retention_analysis` for you.

- **A pack is one subject.** Pick what it is (Character, Location, Prop or Style), its name in the prompt and the
  character's details, then what each of its mods provides (face, hair, skin, body type, clothing, movement) and
  whether it's a reference sheet. A voice mod in the pack is the subject's voice. A mixed pack stays a set of mods,
  each its own subject. This is saved with the pack (the Packs page edits the same character).
- **A mod armed on its own is its own subject**, with a cast saved inside the mod's file.
- **What it writes** shows the lines as they'd come out with that subject alone, updated as you edit.
- **Armed with**: a mod's own Send as, strength, Influence, sound and Remove background. Arming it (Arm page, Library,
  Classic controls, the Prompt Builder's Arm a mod…) starts it with these. On the Arm page, an armed card's **More**
  has **Save as this mod's default** for the settings it has now. Packs keep their own settings.

On the Arm page, **Cast** has **Insert**, **Append window** and **Copy**. The lines use the tags the mods get at that
moment: after your own references, in arming order, Auto or picked. **Insert** replaces those three sections in the
prompt box and keeps the rest (or fills the box when it's empty, or adds them at the top of the first window when
no window has them); **Append window** adds them as the next sliding window. Speaker IDs `(S1)` are left out, since
they follow who speaks first. The rest of the summary is yours to write.

WanGP's Prompt Enhancer gets the same lines in its note about armed mods, and **Deepy** has a **RefMods Cast** tool
that returns them (the last cast the Arm page worked out).

## The Refmods subtab

The Refmods subtab is one app with four pages. The **MiniMax H3 model** at the top is the one every job runs on:
creating, decoding, strength previews, encoder frames and soundtracks.

- **Library** holds every H3 and Flux mod. Pick a folder or pack on the left, search and filter at the top, and click
  a mod to see what's stored in it.
  - Rename or move it, edit its description and concept, or save a copy.
  - **Edit pictures** drops or reorders a picture mod's pictures. **Trim** a voice or soundtrack (scrub through it to set the in and out points), or remove one.
    Neither re-encodes anything, so they're instant.
  - What needs the model runs as a short task: **Decompile**, **Strength preview** (the first picture at a few
    strengths), **Decode to listen**, encoder frames (store them, or refresh a video mod's to cover the whole
    clip), soundtracks, **Clean audio** and **Convert to Flux**.
  - **Replace preview** sets the picture shown for a mod. The mod itself doesn't change.
  - Flux mods store a small preview of each source picture. Older ones show a rough preview worked out from the
    mod itself until you replace it.
  - Ctrl-click or tick several to move, add to a pack, update or delete them together, or drag them onto a folder.

  ![The Library](docs/images/library.png)

- **Create** makes mods for MiniMax H3 or Flux. Drop pictures, videos or an audio file, drag them into order, crop
  pictures and videos (with rotate and mirror), crop a picture to its subject or blur its background, and scrub through videos and audio to set in and out points; **Use frame** and **Use audio** add a still or the kept sound as a new source. Make one mod from all of them or one per picture or video, at **Full** (exact, best
  for faces) or **Compressed** (smaller). The estimate shows the tokens and file size, and **Create** stays locked
  until the mod can be made. Every option from the old Extract tabs is under **Advanced**.

  ![The Create page](docs/images/create.png)

- **Packs** edits packs: their mods, each one's role, strength (up to 2), influence, how it's sent, its sound, and an **On**
  switch that keeps a mod in the pack but leaves it out when the pack is added.
- **Setup** checks that Refmods is hooked into the chosen model, shows the mods Showrunner, Deepy and API tasks
  get, and says where everything is kept.

## The Showrunner Integration

With Showrunner installed, each cast card gets **RefMods** pickers: a **Picture**, a **Video** and a **Voice** mod,
each listing only mods of that kind. A shot that shows the member gets their mods, and if the shot's prompt doesn't
name a mod's label yet, a sentence saying who it is gets added. A voice mod, and a picture or video mod's own
sound, only go into shots where that member has lines.

- **Send as** (multi-picture mods): separate pictures, contact sheet, one label at full size, or one video, as on the
  Arm page.
- **Tag**: Auto, or the `<Picture N>`, `<Video N>` or `<Audio N>` the mod should get. Auto numbers the cast in order,
  after the shot's own references.
- **Its sound**, the max size and the strength are beside them.

The **Showrunner** subtab has the settings for every shot it arms (fit to output, phases 1 and 2, shrink method,
max size). Nothing in Showrunner's folder is changed: turn the part off in **Settings** and Showrunner is as it was.
It replaces the standalone [Showrunner Refmods Integration](https://github.com/jedsdead/Showrunner-Refmods-Integration)
plugin: disable that one in Plugin Manager (Studio's part stays off while it's enabled). Cast cards set up with it
keep their mods; the old "One picture" tick reads as a contact sheet.

## For other plugins

Studio offers a small module, `refmods_studio_api`, to plugins running in the same WanGP (the Video Editor uses it):

```python
import refmods_studio_api as rs   # registered when Studio loads
rs.version                        # 3; goes up when anything below changes shape
rs.list_mods()                    # the Library's mods: id ("h3:<name>" / "flux:<name>"), name, folder, kind, length,
                                  # has_audio, description, concept, packs...
rs.thumb(mod_id, big=False)       # JPEG bytes of a mod's preview, or None
rs.state_rows([{"id": "h3:chars/mara", "strength": 1.0, "on": True}])
                                  # the value for custom_settings["h3_refmod_state"] (JSON), or None
rs.cast(state_value, settings=None)
                                  # version 2: the cast for those mods: subject_definitions, summary,
                                  # retention_analysis and the three as "text", or None
rs.packs()                        # version 3: the saved packs (name, kind, character, members with their roles and
                                  # settings, its voice, and a ready h3_refmod_state value for the switched-on ones)
```

Version 2 also gives each `list_mods()` item its `cast` and `defaults`, and `state_rows` uses a mod's saved settings
for any option a pick leaves out.

A pick can also carry the Arm page's options: `send_as` (pictures, sheet, video, group), `use_audio`, `label`,
`audio_label`, `influence_pct` and `clean`.

## Installing

1. In WanGP's **Plugin Manager**, install from `https://github.com/jedsdead/Refmods-Studio-For-WanGP`, or download
   the release and put its folder in WanGP's `plugins` folder.
2. In **Plugin Manager**, disable **Refmods For Wan GP** and **MiniMax H3 Prompt Builder** if you have them, and
   enable **Refmods Studio**.
3. Restart WanGP.

Refmods Studio won't load while either old plugin is enabled, because the same pipeline hooks would be installed
twice. It says so in the console and on its tab.

## Your data

Nothing needs moving:

- Mods and presets stay in `loras/refmods_plugin/`, as with Refmods For Wan GP. Packs are in its `packs/` folder,
  custom previews in `previews/`, and files added on the Create page in `uploads/`. Mods shrunk to fit a
  generation are kept in `shrink_cache/` (up to 2 GB, oldest first out), so each is re-encoded once per size; the
  folder can be deleted at any time.
- Drafts, saved prompts and saved subjects stay in `loras/h3_prompt_builder/`, as with the Prompt Builder 4.4.0.
  If you're coming from 4.3 or earlier, they're copied in from the old plugin folder the first time Refmods Studio
  starts.
- Refmods Studio's own settings are in `loras/refmods_studio/settings.json`.

## Settings

**Settings** is the last subtab, beside Refmods and Prompt Builder, and it's there whichever part is on. Untick
**Refmods** or **Prompt Builder** to hide that part completely, then restart WanGP. A part that's off isn't loaded at
all (turning off Refmods also removes its pipeline hooks), and the other keeps working. Without Refmods, the Prompt
Builder hides its pack buttons, since packs and armed mods come from Refmods.

**Page size** on the same subtab makes the three pages smaller or larger (80% to 130%) without zooming the rest of
WanGP. It applies straight away, and the browser remembers it.

## Credits

- **Luisa** ([ComfyUI-MiniMaxH3Mod](https://github.com/Luisacaotica/ComfyUI-MiniMaxH3Mod)): the RefMod idea and
  file format. `refmods/core.py` is a close port of its `core.py` (MIT License, (c) 2026 Luisa/luisacaotica).
- **g3n3rativ3** ([MiniMaxH3Mod-for-WanGP](https://github.com/g3n3rativ3/MiniMaxH3Mod-for-WanGP)): the Wan2GP port
  the Refmods half is built on, and the Influence control (1.1). See [`docs/refmods.md`](docs/refmods.md) for what
  came from its later releases.
- **Adudeguyman** ([ComfyUI-Fantastic-MiniMaxH3-PromptBuilder](https://github.com/Adudeguyman/ComfyUI-Fantastic-MiniMaxH3-PromptBuilder)):
  the ideas for coloured tag chips, the prompt library and the scratchpad, and the reference stack and reference
  map that inspired the Arm page's reference order (1.2), built here in this plugin's own way.
- **ComfyUI** ([comfyanonymous/ComfyUI](https://github.com/comfyanonymous/ComfyUI)): the Flux 2 latent-to-RGB factors
  used for the rough previews of older Flux mods.
- **Hearmeman24** ([MAGI-2-RefMods](https://github.com/Hearmeman24/MAGI-2-RefMods)): the MAGI-2 RefMod idea and
  file format, and its strength rule, built here in this plugin's own way.
- **SandAI** (MAGI-2) and **DeepBeepMeep** (WanGP's MAGI-2): the reference
  picture preparation the MAGI-2 mods use, so a mod's latents match what MAGI-2 makes itself.
- **malcolmrey** ([ComfyUI-Flux2Klein9Mod](https://github.com/malcolmamal/ComfyUI-Flux2Klein9Mod)): the Flux 2 /
  Klein RefMod file layout used by the Flux mods.

## License

MIT for the code written for this plugin; see [`LICENSE`](LICENSE). The Refmods half keeps its own terms and
attribution in [`refmods/LICENSE`](refmods/LICENSE), and the Prompt Builder half its MIT licence in
[`builder/LICENSE`](builder/LICENSE).
