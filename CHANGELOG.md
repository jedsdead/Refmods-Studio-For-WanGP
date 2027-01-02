# Changelog

## [2.1.1] — 2027-01-02

- **Create → MAGI-2** no longer asks for a MiniMax H3 model at the top before it starts. MAGI-2 mods need no model.

## [2.1.0] — 2027-01-01

- **MAGI-2 mods can have a voice.** A mod keeps one voice (2 to 30 seconds) as MAGI-2's audio tokens, so arming it
  skips the audio encoding the way its pictures skip the VAE. A mod can be pictures and a voice, or a voice alone.
- **Create → MAGI-2** takes an audio file (its trim picks the part) or, with **Use the clip's own sound**, a
  video's first 30 seconds. Making a voice needs MAGI-2's audio codec, downloaded once if it's missing.
- **Convert to MAGI-2** brings an H3 mod's soundtrack across as the voice, and works on H3 audio mods too.
- **Arming:** voices come after your own audio references, as `<Audio N>`. `<name>` in the prompt names a mod's
  pictures and its voice. Each mod's voice can be left out (**Its voice** on the Arm page, **Voice** in Classic
  controls), and the panel shows the seconds used against MAGI-2's 60.
- The Library plays a mod's voice. The voice is an addition to the ComfyUI MAGI-2-RefMods format, which only reads
  the pictures.

## [2.0.0] — 2027-01-01

- **MAGI-2 RefMods.** Reference mods for **MAGI-2 Full** (and its Q2 / Q1.5 models): a mod keeps a character's
  reference pictures and each picture's Wan 2.2 VAE latent, so arming it skips the VAE step. The files are the
  ComfyUI MAGI-2-RefMods format (`magi2-refmod-1`), so mods made there load here and the other way round.
- **Create → MAGI-2**: from pictures and videos (a video gives pictures at its rate), **Full** or **Compressed**
  to a longest side. It needs only the Wan 2.2 VAE, never the MAGI-2 model, and downloads the VAE once if it's missing.
- **Refmods: MAGI-2 panel** on the Generator page for MAGI-2 Full models, with the Arm page and Classic controls:
  up to 8 mods, each with a strength (below 1 softens the likeness). The mods' pictures come after your own reference
  pictures, up to MAGI-2's 50. Write `<name>` in the prompt for all of a mod's pictures, or their numbers
  (`<Picture N>` or `ref_N`).
- **Library**: MAGI-2 mods get their own folders, badge, previews (their stored pictures), rename, copy, move and
  delete, and arming by right-click. An H3 picture mod has **Convert to MAGI-2**. The Arm tab has a **MAGI-2** switch.
- MAGI-2 mods aren't in the Cast yet, which is still for H3 mods.

## [1.9.3] — 2026-12-28

- **Section headings follow the official Ref2VA guide**: `subject_definitions:`, `summary:`, `retention_analysis:` and
  the rest each on their own line with the text below, without `<...>` tags or closing lines. The Prompt Builder,
  the Arm page's Cast buttons and the bundled H3 prompt-writing guide all write it this way. Insert on the Arm page
  finds both forms, so older prompts with tags get their cast sections replaced too.

## [1.9.2] — 2026-12-28

- **Cast tab** on the Generator page's Refmods panel opens Refmods Studio on its Cast page, instead of turning the
  panel itself into the Cast page with no way back to arming.

## [1.9.1] — 2026-12-28

- `refmods_studio_api` version 3: **`packs()`**, every saved pack with its kind, character, members (roles, what they
  provide, their settings), its voice and a ready `h3_refmod_state` value for its switched-on mods, so another plugin
  (the Video Editor's Cast) can bring in a whole pack as one subject.

## [1.9.0] — 2026-12-28

- **Cast tab** (beside Packs): who each pack or mod is in a prompt. A pack is one subject (Character, Location, Prop
  or Style, its name, the character's details, and what each of its mods provides or whether it's a reference sheet),
  saved with the pack. A mod armed on its own is its own subject, its cast saved in the mod's file. A live preview
  shows the lines it writes.
- **Arm page: Cast to prompt.** Insert, Append window and Copy write `subject_definitions`, the summary's task line
  (with who each subject is and what they come from) and `retention_analysis`, from the armed mods' cast, with the tags
  they get at that moment (after your own references, in arming order, Auto or picked). Insert replaces those three
  sections and keeps the rest of the prompt. No speaker IDs.
- **A mod's own settings**: Send as, strength, Influence, its sound and Remove background, saved per mod (the Cast
  tab, or Save as this mod's default under an armed card's More). Arming the mod starts it with them, from the Arm
  page, the Library, Classic controls and the Prompt Builder's Arm a mod…; packs keep their own.
- The Prompt Enhancer's note about armed mods carries the cast lines, and **Deepy** gets a **RefMods Cast** tool.
- The Prompt Builder uses a loose mod's cast when it drafts subjects from what's sent, and reads armed packs as
  they're saved now, so a change on the Cast or Packs tab applies without arming the pack again.
- `refmods_studio_api` version 2: `cast()`, each mod's `cast` and `defaults` in `list_mods()`, and saved settings
  used by `state_rows()`.

## [1.8.3] — 2026-12-28

- **WanGP's Prompt Enhancer knows about armed mods** (MiniMax H3). Its instructions get a short note listing each
  armed mod's `<Picture N>`, `<Video N>` or `<Audio N>`, numbered after the form's own references as the generation
  numbers them, with the mod's name, kind and saved description. It can't see the mods, so it's told to describe
  them only from that note. The Prompt Builder's own Enhance and Write are unchanged (they already list the labels).

## [1.8.2] — 2026-12-28

- **Flux mods work again on the latest WanGP**, which stopped generations with "patched_encode_image_refs() got an
  unexpected keyword argument 'tile_size'". WanGP's Flux 2 reference encoding now takes a tile size; Refmods' hook
  passes it (and anything WanGP adds later) through. The Flux 3 hook does the same.

## [1.8.1] — 2026-12-25

- **Send to Video Editor sends the cast too** (editors that take it): every Prompt Builder subject, in
  `<Subject N>` order, with its kind, description, its `subject_definitions` line (in the reference layout) and
  which of the sent pictures, voice samples and RefMods are its own (a mod it uses, and the rest of that mod's
  armed pack). The editor adds them to the project's Cast. Older editors get the block as before.

## [1.8.0] — 2026-12-24

- **The Showrunner Integration is now part of Refmods Studio**: RefMods on Showrunner's cast cards, applied to the
  shots that show them, with their labels written into the prompt. It's a third part with its own subtab (shown when
  Showrunner is installed) and its own switch in Settings. It replaces the standalone Showrunner Refmods Integration
  plugin; while that one is enabled, Studio's part stays off and Settings says so. It needs the Refmods part.
- Cast cards get **Send as** for multi-picture mods (separate pictures, contact sheet, one label at full size, one
  video), replacing the "One picture" tick (old cards read it as a contact sheet), and a **Tag** for each mod.
- A multi-picture mod sent as separate pictures now takes one label per picture in the shot's numbering, so the
  cast members after it get the right `<Picture N>`.

## [1.7.2] — 2026-12-24

- Send to Video Editor deletes its copies of the pictures and audio once the editor has taken the block (the editor
  keeps its own copies). If the editor has no folder of its own to copy them into, they're kept; any send older than
  a week is cleared either way.

## [1.7.1] — 2026-12-24

- **Send to Video Editor** in the Prompt Builder (beside Insert into prompt, and in Write), shown while the Video
  Editor plugin is loaded: the prompt goes onto the editor's timeline as a block with its length, the armed mods and
  the Generator page's reference pictures and audio (files from Gradio's temporary folder are copied into Studio's
  data folder first). **Mods to Video Editor** arms the armed mods on the editor's Generate page.
- **`refmods_studio_api`** for other plugins in the same WanGP: `list_mods()`, `thumb()`, `state_rows()` and
  `version` (see "For other plugins" in the README).

## [1.7.0] — 2026-12-18

- **New "Send as" choice: one label, full size** (Arm cards, Classic controls and packs), for mods with several
  pictures. Each picture is still its own full-size reference, but the prompt addresses them all as one
  `<Picture N>`: the text encoder sees every picture after that one label. The pictures after the first go in after
  every other picture, so the other labels still line up with their references. Experimental: H3 wasn't trained with
  several pictures under one label. Separate pictures, contact sheet and one video are unchanged.

## [1.6.9] — 2026-12-16

- The card's **Tag** dropdown offers every tag, as Classic controls do (`<Picture 1>`–`<Picture 20>`,
  `<Video 1>`–`<Video 9>`, `<Audio 1>`–`<Audio 9>`); 1.6.8 offered only the ones in reach and greyed out your own.

## [1.6.8] — 2026-12-16

- **Tag dropdown on every armed mod card**, for mixing mods with references of your own: **Auto**, or any
  `<Picture N>`, `<Video N>` or `<Audio N>` the mod can take, with a **Sound tag** for a sent soundtrack. Picking a tag
  another mod holds swaps the two. It replaces the Label setting under More.
- **The Arm page counts the references loaded on the Generator form**: they take the first numbers (shown as "your
  own reference" in the dropdown and at the top of the reference order), and Auto numbers the mods after them, as
  the generation does. Moving the pointer onto the panel re-reads the form.

## [1.6.7] — 2026-12-13

- **2 Phases Plus's H3 Upscaler tab gets its RefMods panel back.** It builds its own picker with a function from the
  original RefMods plugin that Refmods Studio had replaced ("no attribute '_build_mod_picker_rows'"). That function
  is back for it: six rows of mod and strength, plus "Video mods on sliding windows 2, 3, ...". The mods picked there
  use the defaults for everything else (Influence, labels, how they're sent), as that tab only passes mod and
  strength.

## [1.6.6] — 2026-12-13

- The "Compress mods cannot be combined with Step Skipping" check only applies on models that have WanGP's
  compression; on the others (VDN, FastH3, VEDA, VSA) Compress mods does nothing, so Step Skipping is allowed.

## [1.6.5] — 2026-12-13

- **Compress mods no longer stops generations on models without WanGP's compression** (VDN, FastH3, VEDA and VSA
  models): it turned the compression on there too, and WanGP has no compression LoRA for them
  (`KeyError: 'minimax_h3_lora_reference_compression'`). On those models the mods are now sent whole, with a note in
  the console.

## [1.6.4] — 2026-12-13

- **Deleting a mod disarms it.** A mod deleted in the Library (one, several, or a whole folder) is taken out of the
  armed mods on the Generator page too. Before, its row stayed armed, and a new mod made later with the same name
  was picked up by that old row.
- **Create starts fresh after a mod is made:** the sources, name and description are cleared. The name left in the
  box used to show "A mod with this name exists" for the mod just made. The name box is now empty by default
  (my_mod is used if it stays empty).
- **The Arm page's picker lists each mod once.** A recent mod showed both under Recent and in the full list, which
  looked like two mods (ticking one ticked the other); the list below Recent now leaves those out.

## [1.6.3] — 2026-12-12

- **Prompt Builder: "Arm a mod…"** at the end of every subject's Source and Voice list. It opens a searchable list of
  your MiniMax H3 mods; picking one arms it in the Refmods panel (it shows on the Arm page too) and puts it in that
  slot once the panel has it. For the voice, the list has audio mods and mods with a soundtrack.

## [1.6.2] — 2026-12-12

- **Prompt Builder: mods armed while it's open show up.** It read the armed mods only when the Refmods Studio tab
  was opened (or after Load pack), so a mod armed in the Library or on the Arm page didn't appear in a subject's
  Source or Voice list. It now reads them again every couple of seconds and redraws the subject when they change.

## [1.6.1] — 2026-12-10

- **Undid 1.6.0's change to WanGP's custom-settings limit.** Raising it to six added a sixth set of hidden boxes
  to WanGP's form, but WanGP's form saving has exactly five built in ("Expected 140 arguments ... received 143"),
  which could break saving the form. It isn't needed: the RefMods setting travels with each task through its own
  hook, so the startup message is now a short note instead of a warning.

## [1.6.0] — 2026-12-10

- **Compress mods**, a new panel option (Arm page Options and Classic controls): WanGP's **Compress Control Video
  and Reference Frames** (reference compression, CodecOPSD) for the mods, on MiniMax H3 Ref2VA. Off, On (still and
  flat areas left out) or Strong (video mods keep a tenth). A video mod run went from 32 s a step to 18 s (On) and
  16 s (Strong).
  - WanGP only offers its option when the form has reference pictures or a video, so with only mods armed it never
    turned on; this turns it on, with its LoRA (WanGP downloads it the first time), and also covers the
    generation's own references.
  - A mod has no pixels at generation time, so its latent is decoded once to decide what to leave out, as WanGP
    does from a reference's pixels (upscaling VAEs such as X2 Detail included). The result is kept with the
    shrunk mods, so it happens once per mod and size. The console says how many tokens each mod keeps.
  - Like WanGP's option, it needs **Step Skipping** off; a generation with both is stopped with a message.
  - Mods past WanGP's reference limits, Influence and the aligned guide all work with it.
- The "6 custom settings" warning at startup: WanGP's new compression option made MiniMax H3 Ref2VA declare five
  custom settings of its own, the most WanGP keeps. The RefMods setting already travels with every task through
  its own hook, so nothing was lost; the warning is now a short note.
- **Video mods work with "Use Control Video as Aligned Guide"** (the BFS Character Swap / Head Swap presets). With
  the aligned guide WanGP skips its reference-video slots, so video mods put there never reached the model; they now
  go in as reference videos alongside the guide, with their labels, and the guide isn't counted as `<Video 1>`.

## [1.5.5] — 2026-12-05

- **Classic controls are back to full rows**, as they were before the compact layout: each mod's controls have their
  own labels, Strength and Influence are sliders, and Send as, Include audio, the soundtrack's label, Remove
  background and On sit in a column at the end of the row.

## [1.5.3] — 2026-12-05

- **Remove background in Classic controls**: a **No bg** box on each row, shown for audio mods and for mods whose
  soundtrack is sent. It's the same setting as the Arm page's **Remove background**, so the two stay in sync, and
  it's now kept in packs (Save as pack) and in saved generation settings.

## [1.5.2] — 2026-12-05

- **Remove background**, per armed mod on the Arm page: its sound is sent with the background music and noise taken
  out, voices kept (Wan2GP's own separator, as in the Library's Clean audio). For audio mods and for picture and video
  mods' saved soundtracks. The mod itself doesn't change: the cleaned sound is made once, when a generation first uses
  it, and kept with the shrunk mods. Showrunner, Deepy and API tasks get it too when they use the armed mods.
- **Sound options on the card** for picture and video mods with a saved soundtrack: **Its sound** (sent or left out)
  and, while it's sent, **Remove background**; the soundtrack's label is under **More** while it's sent.

## [1.5.1] — 2026-12-01

- **↻ Refresh** on the Arm page (Studio and the Generator page panels): reloads the mod list and packs, so mods made
  or renamed since the page opened can be armed. Coming back to the page also picks them up on its own.

## [1.5.0] — 2026-12-01

- **Arm page** in Refmods Studio, for **MiniMax H3** and **Flux** mods: the armed mods as cards, grouped by pack,
  with the rest under **Individual mods**. Each card has On, Strength, Influence and its label; **More** holds how
  it's sent, its label, its sound and Remove. A pack's header has its own Influence (it scales its members') and an
  On switch for the whole pack. Flux cards have Strength, Remove and their +N label.
  - **+ Arm a mod** opens a picker: search, kind and folder filters, recent mods; tick several and **Arm**, or
    right-click one to arm it straight away. Packs can be added or swapped in from the same bar.
  - The side shows the reference order with each label to write (and Copy), the picture, video and audio limits,
    the mods' tokens, the panel's options and the Showrunner/Deepy/API switch.
  - **Labels**: H3 numbers references by position, so the Label list offers the places that kind actually has
    (Picture 1, Picture 2–5…). Picking one moves the mod there and pins its kind to the new numbers; **Auto**
    unpins it.
  - **Drag and drop**: a card onto another swaps their places in the reference order; a row of the reference order
    moves; a mod from the picker onto the page arms it; Library cards dropped on the **Arm** tab are armed.
  - **Right-click menus**: a card offers Move to the front, earlier or later, Turn off and Remove; anywhere offers
    Arm a mod and the packs. In the Library, right-click a card (or several selected) to arm or disarm it.
- **The Generator page panels show the same page** (Refmods: MiniMax H3 and Refmods: Flux), compact, and stay in
  sync with Studio both ways. The old rows are under **Classic controls**; **Open in Studio** jumps to the full page.
- **Settings → Generator page panels**: show New controls, Classic controls or both. At least one stays on, and the
  change applies straight away.

## [1.1.1] — 2026-11-28

- The licence files say where the Refmods half comes from: a fork of g3n3rativ3's MiniMaxH3Mod-for-WanGP, used
  under its MIT terms, including the Influence code adapted from it in 1.1.

## [1.1.0] — 2026-11-28

- **Influence**, per mod: how closely the model follows a mod, much like a LoRA's weight. 100 (the default) is the
  model's normal behaviour; lower is looser. A motion mod can be followed loosely instead of just blurred, and
  several mods can be blended. Strength still changes how much detail a mod carries.
  - It uses the noise level H3 was trained with: a reference's condition rows are built at a lower timestep and the
    model is told the same, the way WanGP's own end-image strength works. When the references can't be lined up
    with certainty (remake mode, an unusual mix), it falls back to the default and says so in the console.
  - Picture and video mods, including contact sheets, mods sent as one video, copies, video mods past the two
    native slots, both phases of a two-phase run and the FL2VA route. Not audio: H3 has no per-reference noise
    level for sound.
  - Idea and method from g3n3rativ3's MiniMaxH3Mod-for-WanGP, written for this plugin's references. The value is
    saved as `influence_pct`, the same key the original uses.
- **On**, per row in the panel: untick it to leave a mod out without clearing its row.
- Packs keep each member's Influence (Packs page and Save as pack), and **Include switched-off mods** now loads
  switched-off members with On unticked, so they can be turned on in the panel.

## [1.0.5] — 2026-11-28

- **Shrunk mods are kept on disk.** When a mod is re-encoded smaller to fit a generation, the result is saved in
  `loras/refmods_plugin/shrink_cache/`, so the same mod at the same size and strength is never re-encoded again,
  across restarts too. The folder holds up to 2 GB, oldest first out, and can be deleted at any time.
- Pictures (and contact-sheet cells) are resized on the graphics card between the decode and the encode, instead of
  on the CPU.

## [1.0.4] — 2026-11-28

- **Refresh encoder frames** in a video mod's details rebuilds its frames from the mod itself, spread across the
  whole clip, for video mods made before 1.0.3 (whose frames covered only the first 4 seconds). It runs as a short
  task on the H3 model, like Store encoder frames.

## [1.0.3] — 2026-11-28

- **Video mods' encoder frames cover the whole clip.** A new video mod stores up to 8 frames for the text encoder,
  but they were the first 8 at two a second, so only the first 4 seconds. They're now spread evenly from the first
  frame to the last, the way frames rebuilt for older mods already were. Existing mods keep their frames until
  refreshed (1.0.4).

## [1.0.2] — 2026-11-28

- **Cropping works again.** In 1.0.1 the page-size code took the name of the picture viewer, so dragging the crop
  box or its corners did nothing. Both work at any page size.
- Create's **Prompt-view size** is now called **Encoder frame size**, the name the Library uses, with a note that
  new H3 mods always store them.

## [1.0.1] — 2026-11-26

- **Page size** on the Settings subtab makes Refmods, the Prompt Builder and Settings smaller or larger (80% to
  130%) without zooming the rest of WanGP. It applies straight away to all three, and the browser remembers it.
- The Prompt Builder's subject cards share the row and widen into the free space (up to a card's width, so one
  subject doesn't stretch across the page); long names are cut short instead of wrapping.
- An age typed in full ("in her 40s") no longer comes out as "in her in her 40s".
- The Packs page's note names the Prompt Builder's **Load pack**.
- The README has screenshots, made with invented mods and placeholder pictures, and its out-of-date lines are fixed.

## [1.0.0] — 2026-11-26

First release of Refmods Studio: Refmods and the MiniMax H3 Prompt Builder in one plugin, both as web apps in one
tab with a full-screen mode. The entries below are the changes on the way here.

- The Prompt Builder's header stays on one line. What it read from the Generator page is now the hover on the mode
  buttons.
- The video-mod setting for later windows no longer calls "First frame as a still" recommended.
- In full screen, the subtab bar's blue underline no longer shows through on top of the page.
- **Settings** is its own subtab beside Refmods and Prompt Builder: a small page served by Refmods Studio itself, so
  it's there with either part, or both, turned off. The Gradio fold above the subtabs is gone, so the pages get its
  height.
- In full screen, each page's switch lists the subtabs that exist, Settings included.
- Without Refmods, the Prompt Builder hides its pack buttons.
- **Flux mods have previews.** New Flux mods (including ones converted from H3) store a small JPEG of each source
  picture, so the Library shows them like an H3 mod's frames. Loaders read only the latent, so the files still work
  everywhere. Older Flux mods get a rough preview worked out from the latent (no model needed, the file isn't
  changed); **Replace preview** sets a proper one.

## [0.9.2] — 2026-11-26

Prompt Builder:
- **Draft** on Summary writes who, where and when, with the situation as far as the prompt shows it: "Glory and
  Siren talk on a busy market street at dusk." Where comes from a Location subject, the Scene boxes or the Style
  box; the verb comes from the action (a fight, a conversation, one speaker).
- **Scene** is one row in Insert, above Camera, with one **Add scene** button. Style, where, when, lighting,
  atmosphere, grade and the camera or film it's shot on make one sentence, worded for what's filled in. The Style
  box's separate camera and lens boxes are gone; the lens belongs to the camera row.
- The Scene boxes are saved with the prompt.
- **Subjects** folds away: click its title. The builder remembers whether it's open.

## [0.9.1] — 2026-11-26

- The Prompt Builder's right-click menu really closes now. It was being closed, but its style kept it on screen; the
  name suggestions had the same problem.

## [0.9.0] — 2026-11-26

Prompt Builder:
- **The old builder's options are back**, with its sentence rules:
  - **Scene** under Style: style, where, when, lighting, atmosphere and grade make one opening sentence ("A neo-noir
    scene, set in a dive bar at night, lit by neon glow, with smoke haze.").
  - **Sound** presets, and the **music composer**: instruments, then tempo, then how it develops. Add builds a box
    up, never repeats a sentence and replaces N/A.
  - The **Line** row has a second row: what they do as they speak ("leans in and says"), **same voice as line at**
    (in Reference mode "in the same voice following <Audio N> as her line at …"), **Cut off** (`<cutoff>`) and
    **carries** (`<scenetrans>` with the continuity in words). The next **Shot** writes the receiving half.
  - **Text** writes readable text, quoted exactly: 'A neon sign reading "OPEN" is visible in the frame.'
  - **Window length** checks: past 15 s, or past the slider's 481 frames, it says where your shots start so you can
    split there; under 4 s it says H3 makes 107 frames at least.
  - **Load most recent** and **Load from file…** (a .json from this builder or the old one, or a text file into
    Action).
- **Subject sections** (header): writes T2VA, I2VA, FL2VA or L2VA in the reference layout, with subject definitions,
  retention and the rest, as the H3 guide asks for RefMods in FL2VA. `!Name` gives tags there.
- **Coloured tags** in every box: subjects, pictures, videos, audio, shots and times, lines, `<scenetrans>`/`<cutoff>`
  and `!Name`.
- **Prompt library**: search your saved prompts, star them, sort them into categories, delete them (a copy is kept
  in `prompts/deleted`). A prompt remembers the packs it used, and **Load + arm packs** arms them again.
- **Scratchpad** under Action, saved with the prompt: **Pull from Action** and **Commit to Action** (Undo brings the
  old action back).
- The right-click menu closes when you click anywhere else, scroll, or leave the page.
- **Save as pack** kept turning switched-off mods back on. It keeps their **On** switch now.

Refmods:
- **Include switched-off mods** in the panel's pack row: off (the default), Add pack, Replace all and the Prompt
  Builder's Load pack leave out mods switched off in the pack; on, they load everything.
- **Create**: videos can be cropped, turned and mirrored (on one of their frames; ffmpeg makes the copy and keeps
  the sound). Pictures get **To subject** (crop to the person or object) and **Blur back** (blur the background),
  both with Wan2GP's background removal. The original stays, and the crop dialog's reset brings it back.
- Background removal uses Wan2GP's own remover when the `rembg` package isn't installed.

## [0.8.2] — 2026-11-26

- **Presets keep coming across.** Packs are checked against `presets.json` every time they're listed, so presets saved
  later in Refmods For Wan GP become packs too. The converted ones are remembered, so a pack you delete doesn't come
  back, and an existing pack is never overwritten.
- Fixes from a check across the plugin:
  - `!Name` in T2VA, I2VA, FL2VA and L2VA now becomes the subject's name. Those modes have no subject labels, so
    `<Subject N>` was wrong there.
  - `!Name` is now only expanded in the finished prompt. Drafts and saved prompts used to swap your typed `!Name` for
    tags.
  - The enhancer, and the speaker IDs for the next line, read `!Name` as the subject it names.
  - With the old plugins enabled, or both halves turned off, Refmods Studio could fail to load since it declared full
    screen. Its tab id is the same in every case now.
  - Esc in the Prompt Builder closes the tag menu or the name suggestions before it leaves full screen.
  - The tag Undo is cleared when another prompt is loaded, so it can't bring back the old one.

## [0.8.1] — 2026-11-26

Prompt Builder:
- **The camera composer is back**, with the 4.x builder's rules. Its fields are framing, rig, lens, "of" (what's in
  frame, where `!Name` works), the cut or move verb, the camera move, amplitude and speed, and all of them can be
  typed in.
  - Framing and rig make one shot ("a medium crane shot"), and the lens goes before what's in frame: "The camera cuts
    to a medium close-up shot on an 85mm portrait lens of <Subject 1>. The camera pushes in at slow speed."
  - On **Auto** the opening shot takes no verb, a new shot cuts, and a second camera sentence in the same shot moves.
  - The camera moves are the guide's table plus the 4.x builder's extras.
- **Shot on** in the Style box adds the camera or film and the lens: "Shot on an Arri Alexa digital cinema camera
  using an anamorphic lens."
- **The character creator writes proper sentences again.**
  - Adjectives go in English order before the noun: height, then age, then ethnicity ("a tall 34-year-old East Asian
    woman").
  - What can't go there follows it: "in her early 30s", "of average height", ", six feet tall,".
  - Then one "with" list ("with an athletic build, long wavy red hair and green eyes"), then the clothing. Clothing
    that already has its own verb ("dressed in…") is kept as written.
  - "a" or "an" goes by sound (an 8-year-old, an 85mm, a European).
- A sentence from a button starts in lowercase after a comma, so "[Shot 2] At 00:04.000, the camera cuts to…" reads
  right.

## [0.8.0] — 2026-11-26

Prompt Builder:
- **Tag menu.** Right-click a tag (`<Subject N>`, `<Picture N>`, `<Video N>`, `<Audio N>` or a speaker ID) in a writing
  box to swap it with another or remove it: here, in this box, or everywhere.
  - A subject swapped everywhere takes its subject with it, and one removed everywhere goes from the list, with the
    later subjects moving up.
  - Removing a picture's tag everywhere also takes it off any subject that uses it, so its definition and retention
    lines go.
  - **Undo**, beside the status line, puts it all back.
- Moving or removing a subject card now renumbers its tags in the text too.
- **!Name.** Type `!Jodi` (or `!Jodi Maren`) for a subject; it becomes its tag in the prompt. Tab completes the name.
  A name nobody has is left as typed, with a warning.
- **Phrases**: wording you reuse, with categories and search. Select text and press Ctrl+Enter (or right-click, Save
  as phrase) to keep it; **Phrases** inserts one where you were typing. Kept in `loras/h3_prompt_builder/phrases.json`.
- **Switches.** Each section of the prompt can be switched off above the preview without deleting it, and each
  subject's definition line and retention rows in the subject editor.
- With text selected, right-click also offers Copy, Cut and Remove. Shift+right-click gives the browser's menu.

Refmods:
- **Trim editor:**
  - zoom with − and +, Fit, or the mouse wheel;
  - ← → step a frame (Shift: 10 frames), `[` `]` set in and out, and Home/End jump to them;
  - M mutes, and the readout shows the time from the in point.
- **Use frame** (C) adds the frame at the playhead as a picture, and **Use audio** (A) adds the kept range as an audio
  file. Both are on the Create page.
- **Rotate** and **Mirror** in the crop editor.
- Create won't make a mod that's over **Max tokens**. It used to drop pictures to fit; now it says what to change.

## [0.7.1] — 2026-11-26

- **Full screen**, WanGP's own, as the Video Editor uses it. The button sits at the right of each page's header
  (Refmods and Prompt Builder). In full screen the page fills the window, a Refmods / Prompt Builder switch appears
  beside it, and Esc or the button goes back. `plugin_info.json` declares it (`fullscreen`, `app_url`
  `/refmods-studio`), so WanGP's Apps menu can open Refmods Studio straight in full screen.
- Prompt Builder: the pack picker no longer pushes Load pack onto a second line.

## [0.7.0] — 2026-11-26

- **One Refmods Studio tab.** Refmods and the Prompt Builder are subtabs of it, under one settings fold.
- **Scrub and trim.** A trim editor for videos and audio has a player, a timeline you can click or drag through, in
  and out handles, Set in and Set out at the playhead (I and O), and Play the selection. Sound gets a waveform.
  - On the Create page it's on every video and audio card. A trimmed audio file now starts at its trim, as a
    clip's sound already did, and keeps the trim's length.
  - In the Library, **Choose in and out…** trims a decoded voice or soundtrack.
- **Packs in the Prompt Builder.** A pack can hold a character, with the character creator's fields.
  - **Load pack** arms the pack's mods in the Refmods panel and fills in the subject. Each mod becomes a look source
    providing what its role says (or what was saved with it), and a voice mod becomes the voice.
  - **Save as pack** saves the selected subject's character, its mods and what each one provides.
  - The **Packs** page edits the character too.
- A pack's voice mod is now the subject's voice, rather than a face video's own soundtrack.
- Prompt Builder: only **Time** writes a timestamp. Dialogue lines no longer start with one, and **Shot** writes just
  `[Shot N]`.

## [0.6.0] — 2026-11-26

- **The Refmods tab is one web app** with four pages, Library, Create, Packs and Setup, and one MiniMax H3 model
  picker at the top for every job. The Gradio Extract (H3), Extract (Flux), Decompile, Generate and Auto-arm tabs
  are gone, along with the model picker above them. The panel under the prompt box is unchanged.
- **Create** replaces both Extract tabs, for MiniMax H3 and Flux:
  - drop, choose or paste pictures, videos and an audio file, then drag them into order;
  - crop pictures (free, 1:1, 3:4, 4:3, 9:16, 16:9) and trim videos;
  - one mod from all of them, or one per picture or video;
  - **Full** or **Compressed**, with every old option under **Advanced**;
  - a live estimate of the tokens and file size, with warnings. **Create** stays locked until the mod can be made.
- **Packs** page: edit a pack's mods, roles, strength (0 to 2), how each is sent and its sound, and drag them into
  order. Each mod has an **On** switch: off keeps it in the pack but leaves it out when the pack is added, and the
  Prompt Builder ignores it. Packs also get a subject name for the Prompt Builder and a description.
- **Library** additions:
  - **Add to pack** for one mod or a selection;
  - pack chips that open the pack;
  - **Edit pictures** (drop or reorder a picture mod's pictures) and **Trim** for voices and soundtracks, plus
    **Remove soundtrack**. These cut the stored latents, so nothing is re-encoded.
- **Setup** page: the hook check for the chosen model, what Showrunner, Deepy and API tasks get (with a switch to
  turn it off), and where everything is kept.
- Re-saving a pack from the panel keeps the mods switched off in the editor.

## [0.5.0] — 2026-11-26

- **The Library is a web app**, in the Library subtab of the Refmods tab. It replaces the Library and Decompile
  subtabs and keeps everything they did.
  - Folders and packs on the left, with counts. Make a folder there, delete an empty one, or drag mods onto one to
    move them.
  - Search names, descriptions, concepts and packs. Filter by kind and concept, and sort by name, date, size or
    tokens.
  - Mods are cards with their first stored frame. Badges show the kind, a soundtrack, missing encoder frames and Flux
    mods.
  - The details panel shows the stored frames and what's stored. There you can rename or move a mod, edit its
    description and concept, save a copy, or delete it. Renaming keeps the mod in its packs.
  - Several at once: move, store encoder frames, clean audio, copy a prompt hint, delete.
- **Replace preview**: set the picture shown for a mod, from a file or from a decompiled or strength-preview picture.
  The mod itself doesn't change. Previews are kept in `loras/refmods_plugin/previews/`.
- **Strength preview**: the mod's first picture as the model gets it at three strengths you choose, up to 2.
- **Decode to listen**: a voice or soundtrack decoded and played in the panel.
- Jobs that need the model (decompile, strength preview, encoder frames, soundtracks, clean audio, convert to Flux)
  run as short tasks on the model picked at the top, with their progress shown in the corner.

## [0.4.0] — 2026-11-26

- **Packs.** A pack is a set of mods, each with its role (identity, clothing, reference sheet, pose and motion,
  background, style, voice). The inline panel has a pack row at the top: **Add pack** puts a pack's mods into the
  rows beside what's armed, **Replace all** clears the rows first, **Save as pack** saves the armed rows, and
  **Delete pack** removes one. Packs can be mixed. Mods missing from the folder are skipped and named.
- Presets are now packs. Each saved preset is turned into a pack once; `presets.json` is left where it is.
- The inline panel is compact: one line per mod under a heading row (Mod, Strength, Label, Send as, Sound,
  Soundtrack), still in separate Image, Video and Audio sections. Strength is a number box from 0 to 2.
- The Prompt Builder knows which pack each armed mod came from. **Draft subjects** turns a character pack into one
  subject, with each mod providing what its role says (a face, a costume from a reference sheet, the movement) and
  the pack's voice as the subject's voice. Background and style mods become a location or style subject.
- "voice" is a new concept type, for audio mods and soundtracks.

## [0.3.1] — 2026-11-26

- The live preview scrolls inside its own box, and the checks sit under it instead of being drawn over it in a
  shorter window. The preview panel now stays in view as the form scrolls.

## [0.3.0] — 2026-11-25

The Prompt Builder is now a web app in the Prompt Builder tab, built the way the Video Editor is: its own HTML, CSS
and JavaScript in a frame, served by WanGP, with the Python core behind it doing the labels, the prompt, the checks,
saving and the prompt enhancer.

- Matches the mockups: mode buttons, one toolbar row, label chips with thumbnails, subject cards with the
  character creator underneath, look sources with toggle chips, the insert and line rows, and a live preview with
  the labels, shots and lines highlighted and the checks under it. Follows WanGP's light or dark theme.
- Reads the Generator page each time the tab is opened (WanGP saves the form just before), including the armed
  mods. The note under the labels says when it was read.
- Insert into prompt, Append window and Append as new scene write straight into the Generator page's prompt box,
  and Check the prompt box reads it as it is.
- Location, prop and style subjects show only a name and a description. Look sources show the ones in use plus one
  free row.
- The enhancer runs as a background job with its progress in the status line; Write it all opens in a dialog, with
  Stop.
- **Draft from what's sent** adds a subject for each picture or mod that has none.
- The strip under the prompt box is gone. The Gradio builder from 0.2 stays as the fallback if the web app can't
  start.

## [0.2.4] — 2026-11-25

- **Write [/duration]** beside Length opens the prompt with WanGP's `[/duration=…s]` window command, from the
  Length. **Append as new scene** merges `/new_shot` into it (`[/duration=10s,/new_shot]`) rather than adding a
  second command. Saved with the prompt and the draft.

## [0.2.3] — 2026-11-25

- **Each look source is set on its own.** A subject has up to four sources, each with its own ticks for what it
  provides (face, hair, skin, body type, clothing, movement) and its own reference-sheet box, so `<Video 1>` can give
  the face and `<Picture 1>` the costume. Subject definitions and retention follow each source: a video gets the
  guide's "only her appearance is taken from it" clause, a movement-only source is `transferred`, and the
  description says which features come from which label. A check flags a feature claimed by two sources. Packs
  will fill these rows in later.
- **Summary: Draft from the form** writes who and where from the subjects, and **Enhance** asks the prompt enhancer
  for one or two sentences on the situation, both with Undo.
- Time, Shot, Camera and Insert line always go into the Action box (at its cursor, or at the end). Subject and the
  label chips still go into the writing box last clicked.

## [0.2.2] — 2026-11-25

- Typing in the character creator with no subject yet starts subject 1. Before, nothing happened until **+ New
  subject** (was + Add subject) had been pressed, and nothing said so.
- A **Time** button inserts `At 00:04.000, ` from the *At* box.
- Inserts only go into the builder's writing boxes (Summary, Style, Action, Sound, Music): the one last clicked, or
  Action. Before, they went into whatever box was clicked last, the creator's fields included. The strip's label
  chips always go into WanGP's prompt box.

## [0.2.1] — 2026-11-25

- The format check reads prompts written with section tags (`<subject_definitions>` ... `</subject_definitions>`),
  the H3 guide's default format. Before, every window of such a prompt failed as having no fields.
- It also follows the default format on two points: an `<Audio N>` retention line may end with its speaker ID, and
  a subject whose picture or video has a retention line needs none of its own.
- **Check the prompt box** reads each window's format from the text instead of assuming the detected mode, sums up
  the word counts in one line, and says plainly when labels point at nothing because nothing is loaded or armed.
- Auto picks Reference on a Ref2VA model even with nothing loaded: subjects are then defined by their descriptions.
- Reference mode writes each section between its tags, as the guide's default format does.

## [0.2.0] — 2026-11-25

The Prompt Builder, reworked.

- **Reads the Generator page.** The builder sees the start and end images, reference images, reference videos,
  audio references and the source video loaded on the Generator page, and the mods armed in the Refmods panel. It
  loads nothing itself.
- **Modes are picked automatically** (T2VA, I2VA, FL2VA, L2VA, Reference) from what's loaded, with buttons to
  override.
- **Labels.** Everything the generation sends is shown as a label chip, numbered the way the pipeline numbers it
  (start or continued frame, end image, the generation's own references, then mods). Click a chip to insert its
  label where you were typing, in the builder or the prompt box. A dashed chip is sent but not used yet.
- **Subjects with the character creator.** Each subject can take its look from a picture or a mod, or from its
  description only, and its voice from an audio reference, a voice mod, or just gender and tone. Tick which
  features come from the picture; it sets fully or partially preserved. Reference sheets get the one-figure
  sentence. Subjects save to and load from the library.
- **Insert row:** Shot (with its time), Camera (the guide's moves, amplitude and speed), Subject, and a Dialogue row
  with speaker, tone, language and voiceover. Everything follows the bundled H3 guide: subject definitions,
  retention, `<d>[English] ...</d>` lines, speaker IDs in order of who speaks first, no voice types.
- **Enhance** buttons on Action, Sound and Music, each with Undo, and the full writer under the preview.
- **Live preview and checks:** the finished prompt as you type, the guide's format check, labels cited but not sent,
  sent but not used, H3's caps, shot times, dialogue length and the 7,000-character limit.
- **A compact strip under the prompt box** with the detected mode, the label chips and a check of the prompt box.
- Drafts and saved prompts from the 4.x builder load into the new form: the text and subjects come across.
- The old builder is still there as a fallback if the new one fails to start.

## [0.1.0] — 2026-11-25

First version: Refmods For Wan GP `0.38.1-fork.58` and MiniMax H3 Prompt Builder `4.4.0` as two halves of one
plugin, unchanged apart from what the move needed.

- One host plugin loads both halves, each in its own error guard, so one failing to start doesn't take the other
  down. The settings fold at the top of each tab says which half didn't load.
- Refuses to load while Refmods For Wan GP (or g3n3rativ3's original port) or the MiniMax H3 Prompt Builder is
  enabled, with a message in the console and on its tab.
- **Refmods Studio settings** at the top of each tab: turn either half off.
- A one-time copy of Prompt Builder data from a 4.3-or-earlier install. 4.4.0 data is already in
  `loras/h3_prompt_builder/` and is used as it is.
- The builder's tab is now called **Prompt Builder** (was H3 Builder). Its H3 guide and knowledge folder moved
  to the plugin's top level, where WanGP looks for Deepy skills.
- Other plugins that look for Refmods by module still find it: Showrunner Refmods Integration finds the storage
  and patches modules, and 2 Phases Plus finds `PlugIn_Id` and `MiniMaxH3RefModsPlugin` on the plugin module.
