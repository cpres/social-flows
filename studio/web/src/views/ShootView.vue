<template>
  <main v-if="error" class="screen-msg">{{ error }} · <RouterLink to="/">back</RouterLink></main>
  <main v-else-if="loading" class="screen-msg muted">Loading clips…</main>
  <main v-else class="screen">
    <section class="headbar">
      <RouterLink to="/" class="back" title="Home">←</RouterLink>
      <div class="title">
        <form v-if="naming" class="nickform" @submit.prevent="saveNickname">
          <input
            ref="nickEl" v-model="nickDraft" maxlength="80" placeholder="A nickname, e.g. Garden build"
            enterkeyhint="done" @keydown.esc="naming = false"
          />
          <button class="btn small primary" type="submit">Save</button>
          <button class="btn small" type="button" @click="naming = false">Cancel</button>
          <button v-if="nickname" class="link small" type="button" @click="nickDraft = ''; saveNickname()">Remove</button>
        </form>
        <h1 v-else>
          {{ nickname || folderTitle(name) }}
          <button class="nickbtn" @click="startNaming" :title="nickname ? 'Change its nickname' : 'Give it a nickname, to find it again on Home'"
                  :aria-label="nickname ? 'Change nickname' : 'Add nickname'">✎<span v-if="!nickname" class="nickhint"> Name it</span></button>
        </h1>
        <p v-if="nickname && !naming" class="nickdate">{{ folderTitle(name) }}</p>
        <p class="muted">
          {{ media.length }} files · {{ items.length }} part{{ items.length === 1 ? '' : 's' }} tagged into reels
          <template v-if="intent?.albumLink"> ·
            <a :href="intent.albumLink" target="_blank" rel="noopener" title="The Google Photos album this came from">album ↗</a></template>
        </p>
        <p v-if="contentSummary" class="content">{{ contentSummary }}</p>
      </div>
      <button
        v-if="draftAt" class="btn" @click="weave"
        :title="`Pick up the weave you started (saved ${savedAt(draftAt)})`"
      >⧉ Continue weave draft</button>
      <button
        class="btn primary pickfor" :class="{ active: choosing }" :disabled="!media.length"
        @click="choosing ? (choosing = false) : startChoosing()"
        title="Tap the clips and photos you want, then make a reel from just those"
      >✓ Pick for a reel<template v-if="chosen.size"> ({{ chosen.size }})</template></button>
      <button class="btn" @click="makingReel = true" title="Make a reel from everything in this folder, in a style you pick">
        {{ hasSidecar ? 'Turn earlier trims into a reel' : 'Make a reel from this folder' }}
      </button>
      <NewReelDialog
        v-if="makingFromPicks" :folder="name" :default-name="folderTitle(name)" :content="pickedContent"
        :only="[...chosen]" :initial-style="intent?.style || 'relay'" :initial-target="intent?.target ?? undefined"
        @close="makingFromPicks = false"
      />
      <NewReelDialog
        v-if="makingReel" :folder="name" :default-name="folderTitle(name)" :content="content"
        :initial-style="intent?.style || ''" :initial-target="intent?.target ?? undefined" @close="makingReel = false"
      />
      <button
        v-if="!library"
        class="btn" :class="{ active: picking }" @click="picking ? stopPicking() : startPicking()" :disabled="!media.length"
        title="Move clips or photos into another shoot folder, or delete them"
      >↪ Move or delete files</button>
      <span v-else class="muted libnote" title="These are the originals, kept by your photo library: they're only read here">From your photo library</span>
    </section>
    <p v-if="imported?.length && !picking" class="justin muted">
      Just imported {{ imported.length }} file{{ imported.length === 1 ? '' : 's' }} here.
      Wrong folder? <button class="link" @click="startPicking(imported)">Move {{ imported.length === 1 ? 'it' : 'them' }}</button>
    </p>
    <p v-if="movedTo" class="justin">
      Moved {{ movedTo.count }} file{{ movedTo.count === 1 ? '' : 's' }} to
      <RouterLink :to="`/shoot/${encodeURIComponent(movedTo.folder)}`">{{ folderTitle(movedTo.folder) }}</RouterLink>.
    </p>
    <p v-if="deletedCount" class="justin">
      Deleted {{ deletedCount }} file{{ deletedCount === 1 ? '' : 's' }}. They're in the Trash if you want them back.
    </p>
    <WeavePrompt
      v-if="offer" :videos="offer.videos" :long="offer.long" :photos="offer.photos" :draft="!!draftAt"
      @weave="weave" @dismiss="dismissOffer"
    />

    <!-- Pick for a reel: every file as a tile; tap to put it in or take it out. -->
    <section v-if="choosing && media.length" class="choose">
      <div class="choosehead">
        <p class="muted">Tap what goes in the reel. <span class="hideonphone">⤢ opens one to look closer.</span></p>
        <div class="quick">
          <button class="chip" @click="chooseWhere(() => true)">All</button>
          <button class="chip" @click="chooseWhere((m) => m.kind === 'video')" v-if="pickCounts.allVideos">Videos</button>
          <button class="chip" @click="chooseWhere((m) => m.kind === 'photo')" v-if="pickCounts.allPhotos">Photos</button>
          <button class="chip" @click="chooseWhere((m) => !partsOf(m.id).length)" v-if="media.some((m) => partsOf(m.id).length)">Not in a reel yet</button>
          <button class="chip" @click="clearChosen" :disabled="!chosen.size">None</button>
        </div>
      </div>
      <div class="tilegrid">
        <div
          v-for="(m, i) in media" :key="m.id" class="ptile" :class="{ on: chosen.has(m.id) }"
          role="checkbox" tabindex="0" :aria-checked="chosen.has(m.id)" :aria-label="m.file"
          @click="toggleChosen(m.id)" @keydown.enter.space.prevent="toggleChosen(m.id)"
        >
          <img :src="api.thumb(m.folder, m.file, m.kind === 'video' ? draftOf(m).start : 0, 360)" loading="lazy" alt="" draggable="false" />
          <span class="check" aria-hidden="true">{{ chosen.has(m.id) ? '✓' : '' }}</span>
          <button class="look" @click.stop="lookAt(i)" title="Open it to look closer (your picks are kept)" aria-label="Open">⤢</button>
          <span class="len">{{ m.kind === 'video' ? `▶ ${fmtDuration(m.duration)}` : 'photo' }}</span>
          <span class="at">{{ clockTime(m.capturedAt) }}</span>
          <span class="dots" v-if="partsOf(m.id).length">
            <i v-for="p in partsOf(m.id)" :key="p.id" :style="{ background: reelColor(p.reelId) }" :title="`In ${reelName(p.reelId)}`"></i>
          </span>
        </div>
      </div>
      <div class="choosebar">
        <span class="sum">
          <b>{{ chosen.size }}</b> picked
          <small class="muted" v-if="chosen.size">{{ pickCounts.line }}</small>
        </span>
        <button class="btn" @click="choosing = false">Done</button>
        <button class="btn primary" :disabled="!chosen.size || loadingPicks" @click="makeFromPicks">
          {{ loadingPicks ? 'One moment…' : 'Make a reel →' }}
        </button>
      </div>
    </section>

    <div class="workspace" v-else-if="media.length">
      <aside class="cliplist" :class="{ pickingfiles: picking }" ref="listEl">
        <div v-if="picking" class="pickbar">
          <span><b>{{ picked.size }}</b> picked ·
            <button class="link" @click="pickAll(true)">All</button> ·
            <button class="link" @click="pickAll(false)">None</button></span>
          <span class="spacer"></span>
          <button class="btn small" @click="stopPicking">Cancel</button>
          <button class="btn small primary" :disabled="!picked.size" @click="moving = true">Move {{ picked.size || '' }}…</button>
          <button class="btn small danger" :disabled="!picked.size" @click="deleting = true">Delete…</button>
        </div>
        <button class="refresh" @click="reload(true)" :disabled="refreshing" title="Look for new clips in this folder">
          ↻ {{ refreshing ? 'Checking…' : 'Check for new clips' }}
          <span v-if="newCount" class="new">+{{ newCount }} new</span>
        </button>
        <p v-if="checkNote" class="muted checknote">{{ checkNote }}</p>
        <ClipCard
          v-for="(m, i) in media" :key="m.id" :media="m"
          :thumb-time="m.kind === 'video' ? draftOf(m).start : 0"
          :sub="clockTime(m.capturedAt) + (m.id === cover ? ' · ★ cover' : '') + (m.moved ? ' · moved' : '') + (kept.has(m.id) ? ' · picked' : '')"
          :dots="partsOf(m.id).map((p) => ({ color: reelColor(p.reelId), label: reelName(p.reelId) }))"
          :selected="!picking && i === selected" :used="partsOf(m.id).length > 0"
          :draggable="!picking && media.length > 1"
          :class="{ dragging: dragFrom === i, 'drop-before': dropAt?.i === i && !dropAt.after,
                    'drop-after': dropAt?.i === i && dropAt.after }"
          @dragstart="dragStart(i, $event)" @dragover.prevent="dragOver(i, $event)"
          @dragleave="dropAt = null" @drop.prevent="drop" @dragend="dragFrom = dropAt = null"
          @select="picking ? togglePick(m.id) : select(i)"
        >
          <input v-if="picking" type="checkbox" class="pickbox" :checked="picked.has(m.id)" tabindex="-1" />
          <button
            v-else-if="m.moved" class="unmove" @click.stop="putBack(m)"
            :title="`Moved here by hand. Put it back where it was taken (${clockTime(m.takenAt)})`"
          >↺</button>
        </ClipCard>
        <button class="refresh" @click="reload(true)" :disabled="refreshing" title="Look for new clips in this folder">
          ↻ {{ refreshing ? 'Checking…' : 'Check for new clips' }}
        </button>
        <p v-if="checkNote" class="muted checknote">{{ checkNote }}</p>
        <button
          v-if="intent?.source === 'gphotos'" class="refresh" @click="addingFromGoogle = true"
          title="Bring more of the album into this shoot; what's already here is skipped"
        >＋ Import more from Google Photos</button>
        <!-- at the top of the page, not inside the list, so the preview can't cover it -->
        <Teleport to="body">
          <GooglePhotosImport
            v-if="addingFromGoogle" :into="name" :intent="intent"
            @close="addingFromGoogle = false" @imported="addedFromGoogle"
          />
        </Teleport>
      </aside>

      <section class="editor" v-if="current">
        <div class="preview-col">
          <div class="stagewrap">
          <ReelFrame
            :key="current.id" :media="current" :fit="current.kind === 'video' && range.layout ? range.layout : 'fill'"
            :guides="guides" muted
            :focus-x="range.focusX ?? 0.5" :focus-y="range.focusY ?? 0.5" :zoom="range.zoom || 1" :poster-time="range.start"
            :bind-video="(el) => (player.video.value = el)" :cap-h="phoneCap"
            @loaded="onLoaded" @play="player.events.onPlay" @pause="player.events.onPause"
            @error="player.events.onError" @toggle="player.toggle" @focus="setFocus"
          >
            <p v-if="player.failed.value" class="unplayable">
              This browser can't play this file's codec (HEVC often won't play in Chrome — try Safari).
              Thumbnails and trimming still work.
            </p>
          </ReelFrame>
          <PlayOverlay v-if="current.kind === 'video'" :playing="player.playing.value" @toggle="player.toggle" />
          </div>
          <label class="guides-toggle muted"><input type="checkbox" v-model="guides" /> Show Instagram overlays <kbd>G</kbd></label>
          <!-- Phones: the shoot's files as a strip under the preview, in place of the list. -->
          <div class="stripnav">
            <button class="navbtn" :disabled="selected <= 0" @click="select(selected - 1)" aria-label="Previous">‹</button>
            <span class="where">
              <b>{{ selected + 1 }}</b> of {{ media.length }} · {{ clockTime(current.capturedAt) }}
              <template v-if="current.kind === 'video'"> · {{ fmtDuration(current.duration) }}</template>
              <template v-else> · photo</template>
            </span>
            <button class="navbtn" :disabled="selected >= media.length - 1" @click="select(selected + 1)" aria-label="Next">›</button>
          </div>
          <div class="strip" ref="stripEl">
            <button
              v-for="(m, i) in media" :key="m.id" class="stile"
              :class="{ on: i === selected, used: partsOf(m.id).length > 0 }" @click="select(i)" :aria-label="m.file"
            >
              <img :src="api.thumb(m.folder, m.file, m.kind === 'video' ? draftOf(m).start : 0, 200)" loading="lazy" alt="" draggable="false" />
              <span class="slen">{{ m.kind === 'video' ? fmtDuration(m.duration) : '◻' }}</span>
              <span class="sdots" v-if="partsOf(m.id).length">
                <i v-for="p in partsOf(m.id)" :key="p.id" :style="{ background: reelColor(p.reelId) }"></i>
              </span>
            </button>
            <button class="stile more" @click="reload(true)" :disabled="refreshing" title="Look for new clips in this folder">
              {{ refreshing ? '…' : '↻' }}
            </button>
          </div>
          <p v-if="checkNote" class="muted checknote stripnote">{{ checkNote }}</p>
        </div>

        <div class="edit-col">

        <p v-if="active" class="editing" :style="{ borderColor: reelColor(active.reelId) }">
          Editing its part in <b>{{ reelName(active.reelId) }}</b> — changes save as you go.
          <button class="btn small" @click="activeId = null">Done</button>
        </p>

        <template v-if="current.kind === 'video'">
          <TrimBar
            :duration="current.duration" :start="range.start" :length="range.length"
            :playhead="player.playhead.value" :segments="segments"
            :thumb-at="(t) => api.thumb(current.folder, current.file, t, 160)"
            :pins="pins" :suggested="suggested" :pin-on="pinSel"
            @update="setRange" @seek="player.seek" @pick="activeId = $event"
            @pin-click="pickPin" @pin-move="movePin" @pin-drop="dropPin" @pin-remove="removePin"
            @suggest-click="(i) => jumpTo(suggested[i])"
          >
            <template #corner>
              <button
                class="speed" :class="{ on: rate > 1 }" @click="nextRate"
                :title="rate > 1 ? `Playing at ${rate}×: click for ${rate === 2 ? '4×' : 'normal speed'} (S)` : 'Watch faster: click for 2×, again for 4× (S)'"
              >▶▶ {{ rate > 1 ? `${rate}×` : '1×' }}</button>
            </template>
          </TrimBar>
          <div class="controls">
            <button class="btn" @click="player.toggle">{{ player.playing.value ? 'Pause' : 'Play' }} <kbd>Enter</kbd></button>
            <button class="btn" :class="{ active: player.playingPart.value }" @click="player.playPart">▶ Play selection <kbd>Space</kbd></button>
            <span class="muted mono">{{ fmtTime(player.playhead.value) }}</span>
            <span class="spacer"></span>
            <button class="btn small" @click="setIn">Start here <kbd>I</kbd></button>
            <button class="btn small" @click="setOut">End here <kbd>O</kbd></button>
          </div>
          <!-- Highlights: every ★ as a row. Tap one to go there and change it:
               nudge it, move it to the playhead, or take it off. -->
          <div class="hl">
            <div class="hlhead">
              <h3>Highlights<span class="muted" v-if="pins.length"> · {{ pins.length }}</span></h3>
              <button class="btn primary hladd" @click="addPinHere" title="Mark the moment at the playhead (H)">
                ★ Add at {{ fmtTime(player.playhead.value) }} <kbd>H</kbd>
              </button>
            </div>

            <div
              v-for="(t, i) in pins" :key="`p${i}`" class="hlrow" :class="{ on: i === pinSel }"
            >
              <button class="hlmain" @click="pickPin(i)" :aria-expanded="i === pinSel">
                <img :src="api.thumb(current.folder, current.file, t, 160)" loading="lazy" alt="" />
                <span class="hlt"><span class="star">★</span> {{ fmtTime(t) }}</span>
                <span class="muted hlgo">{{ i === pinSel ? 'editing' : 'tap to edit' }}</span>
              </button>
              <div v-if="i === pinSel" class="hledit">
                <div class="nudges">
                  <button class="btn" @click="nudgePin(i, -1)">−1s</button>
                  <button class="btn" @click="nudgePin(i, -0.1)">−0.1</button>
                  <button class="btn" @click="nudgePin(i, 0.1)">+0.1</button>
                  <button class="btn" @click="nudgePin(i, 1)">+1s</button>
                </div>
                <div class="hlacts">
                  <button class="btn" @click="playAround(t)">▶ Play from 2s before</button>
                  <button class="btn" @click="pinToPlayhead(i)" :disabled="Math.abs(player.playhead.value - t) < 0.05"
                          title="Move this ★ to where the playhead is">⌖ Move to {{ fmtTime(player.playhead.value) }}</button>
                  <span class="spacer"></span>
                  <button class="btn danger" @click="removePin(i)">✕ Remove</button>
                </div>
              </div>
            </div>

            <template v-if="!pins.length && isLong">
              <p class="muted small" v-if="measuringMoments">Finding the busy moments…</p>
              <template v-else-if="suggested.length">
                <p class="muted small hlnote">No highlights yet: reels use these ☆ suggested moments. Keep them to change them, or add your own (then only yours are used).</p>
                <div v-for="(t, i) in suggested" :key="`s${i}`" class="hlrow ghost">
                  <button class="hlmain" @click="jumpTo(t)">
                    <img :src="api.thumb(current.folder, current.file, t, 160)" loading="lazy" alt="" />
                    <span class="hlt"><span class="star">☆</span> {{ fmtTime(t) }}</span>
                    <span class="muted hlgo">go there</span>
                  </button>
                </div>
                <button class="btn hlkeep" @click="keepSuggested">Keep these {{ suggested.length }} to edit them</button>
              </template>
            </template>
            <p class="muted small hlnote" v-else-if="!pins.length">
              Play or scrub to a moment, then <b>★ Add</b>. Reels made from this shoot focus on your highlights.
            </p>
            <p class="muted small hlnote" v-else-if="isLong">
              Reels focus on these {{ pins.length }}: with fewer stretches than highlights, the ones nearest where they'd fall.
              On the bar, drag a ★ to move it.
            </p>
          </div>
          <div class="controls amount" v-if="isLong">
            <span class="muted small">How much of this clip</span>
            <button
              v-for="a in AMOUNTS" :key="a.v" class="btn small" :class="{ active: (current.amount || 0) === a.v }"
              :title="a.hint" @click="setAmount(a.v)"
            >{{ a.label }}</button>
          </div>
        </template>

        <TimingFields
          :kind="current.kind" :start="range.start" :length="range.length"
          :duration="current.duration" @update="setRange"
        >
          <p v-if="!active && kept.has(current.id)" class="muted kept">
            Kept for this file: reels and Weave start from this pick.
            <button class="link" @click="resetPick">Reset</button>
          </p>
        </TimingFields>

        <div class="panel" v-if="current.kind === 'video'">
          <h3>Layout</h3>
          <div class="chips">
            <button
              v-for="l in LAYOUTS" :key="l.v" class="btn small" :class="{ active: (range.layout || 'fill') === l.v }"
              @click="setLayout(l.v)" :title="l.hint"
            >{{ l.label }}</button>
          </div>
          <p class="muted hint">{{ LAYOUTS.find((l) => l.v === (range.layout || 'fill')).hint }}</p>
        </div>

        <div class="panel" v-if="!active">
          <h3>{{ current.kind === 'video' ? 'Add this selection to a reel' : 'Use this photo in' }}</h3>
          <!-- this shoot's reels, one click (and 1–9) each; any other by typing its name -->
          <div class="chips" v-if="shootReels.length">
            <button
              v-for="(r, i) in shootReels" :key="r.id" class="reelchip"
              :class="{ on: current.kind === 'photo' && partsOf(current.id).some((p) => p.reelId === r.id) }"
              @click="tag(r)"
            >
              <span class="sw" :style="{ background: reelColor(r.id) }"></span>
              {{ r.name }}
              <span class="count" v-if="countIn(r.id)" :title="`${countIn(r.id)} part(s) of this clip already in ${r.name}`">{{ countIn(r.id) }} here</span>
              <kbd v-if="i < 9" class="key" :title="`Press ${i + 1} to add`">{{ i + 1 }}</kbd>
            </button>
          </div>
          <ReelPicker
            ref="picker" :reels="pickable" :color-of="reelColor" :note="(r) => countIn(r.id) ? `${countIn(r.id)} here` : ''"
            @pick="addTo" @create="newReelAndTag"
          />
          <div class="coverrow">
            <button
              class="btn small" :class="{ active: current.id === cover }" @click="toggleCover"
              :title="current.id === cover ? 'Stop using this as the cover'
                : 'New reels from this shoot open on a few seconds of this (it still plays in its own place too)'"
            >{{ current.id === cover ? '★ Cover' : '☆ Use as cover' }}</button>
            <small class="muted" v-if="current.id === cover">New reels from this shoot open with it, as a teaser.</small>
          </div>
          <p class="muted flash" v-if="flash">{{ flash }}</p>
        </div>

        <div class="panel" v-if="partsOf(current.id).length">
          <h3>In reels</h3>
          <div
            v-for="p in partsOf(current.id)" :key="p.id" class="partrow"
            :class="{ activepart: p.id === activeId }"
          >
            <span class="sw" :style="{ background: reelColor(p.reelId) }"></span>
            <RouterLink :to="`/reel/${p.reelId}?item=${p.id}`" class="reelname">{{ reelName(p.reelId) }}</RouterLink>
            <span class="mono" v-if="current.kind === 'video'">{{ fmtTime(p.start) }} → {{ fmtTime(p.start + p.length) }}</span>
            <b class="mono">{{ p.length.toFixed(1) }}s</b>
            <span class="spacer"></span>
            <button class="btn small" @click="activeId = p.id; player.seek(p.start)">Edit</button>
            <button class="btn small" @click="untag(p)" title="Remove from this reel">Remove</button>
          </div>
        </div>

        <p class="muted keys">
          <kbd>Space</kbd> play selection · <kbd>Enter</kbd> play/pause whole clip · <kbd>I</kbd>/<kbd>O</kbd> start/end at playhead ·
          <kbd>←</kbd>/<kbd>→</kbd> nudge 0.1s · <kbd>↑</kbd>/<kbd>↓</kbd> previous/next · <kbd>H</kbd> highlight · <kbd>S</kbd> speed 1×/2×/4× ·
          <kbd>1</kbd>–<kbd>9</kbd> add to this shoot's reels · <kbd>A</kbd> add to any reel · <kbd>G</kbd> Instagram overlays
        </p>
        </div>
      </section>
    </div>
    <p v-else class="muted">No clips or photos in this folder.</p>
    <MoveDialog
      v-if="moving" :from="name" :files="media.filter((m) => picked.has(m.id))"
      :all="picked.size === media.length" @close="moving = false" @moved="moved"
    />
    <DeleteDialog
      v-if="deleting" :from="name" :files="media.filter((m) => picked.has(m.id))"
      :parts="items.filter((p) => picked.has(p.mediaId)).length"
      :all="picked.size === media.length" @close="deleting = false" @deleted="deleted"
    />
  </main>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, debouncedSaver } from '../api'
import { usePlayer } from '../player'
import { useRefreshOnFocus } from '../refresh'
import { clockTime, fitRange, fmtDuration, fmtTime, folderTitle, reelColor, savedAt } from '../time'
import ClipCard from '../components/ClipCard.vue'
import MoveDialog from '../components/MoveDialog.vue'
import DeleteDialog from '../components/DeleteDialog.vue'
import ReelFrame from '../components/ReelFrame.vue'
import TimingFields from '../components/TimingFields.vue'
import TrimBar from '../components/TrimBar.vue'
import WeavePrompt from '../components/WeavePrompt.vue'
import NewReelDialog from '../components/NewReelDialog.vue'
import GooglePhotosImport from '../components/GooglePhotosImport.vue'
import PlayOverlay from '../components/PlayOverlay.vue'
import ReelPicker from '../components/ReelPicker.vue'
import { contentLine } from '../reelStyles'

const props = defineProps({ name: { type: String, required: true } })
const emit = defineEmits(['root'])
const router = useRouter()
const route = useRoute()

const media = ref([])
const items = ref([])
const reels = ref([])
const hasSidecar = ref(false)
const draftAt = ref(null)      // a Weave draft for this shoot, saved then
const selected = ref(0)
const activeId = ref(null)     // a saved part being edited, or null for a new selection
const drafts = reactive({})    // mediaId -> { start, length, ... } picked here, kept on the server
const kept = reactive(new Set())  // mediaIds whose pick is saved
const loading = ref(true)
const error = ref('')
const flash = ref('')
const listEl = ref(null)

const current = computed(() => media.value[selected.value])
const active = computed(() => items.value.find((p) => p.id === activeId.value && p.mediaId === current.value?.id))
const range = computed(() => active.value || draftOf(current.value))
const player = usePlayer(() => range.value)

const partsOf = (mediaId) => items.value.filter((p) => p.mediaId === mediaId).sort((a, b) => a.start - b.start)
const countIn = (reelId) => partsOf(current.value.id).filter((p) => p.reelId === reelId).length
const allReels = ref([])   // archived too, for names of parts already in them
const reelName = (id) => (reels.value.find((r) => r.id === id) || allReels.value.find((r) => r.id === id))?.name ?? 'reel'
const segments = computed(() =>
  partsOf(current.value.id)
    .filter((p) => p.id !== activeId.value)
    .map((p) => ({ id: p.id, start: p.start, length: p.length, color: reelColor(p.reelId),
                   label: `${reelName(p.reelId)} · ${fmtTime(p.start)} (${p.length.toFixed(1)}s)` })))

const LONG_CLIP = 10   // seconds: as relay.py LONG_THRESHOLD
const DEFAULT_LENGTH = 2   // seconds, for a new selection on a video

// A clip's selection: the one picked here before, else a fresh one where
// the engine would cut by default.
function initDraft(m) {
  // A long clip's short pick (from before highlights, a guess at one moment)
  // isn't shown: it opens whole, keeping the pick's framing. Relay ignores a
  // pick that short anyway; the pick is replaced once the selection changes.
  if (m.pick && m.kind === 'video' && m.duration >= LONG_CLIP && m.pick.length < LONG_CLIP) {
    drafts[m.id] = { ...m.pick, start: 0, length: m.duration }
    kept.delete(m.id)
    return
  }
  if (m.pick) {
    drafts[m.id] = { ...m.pick }
    kept.add(m.id)
    return
  }
  kept.delete(m.id)
  // A video starts as all of itself: its highlights (or suggested moments)
  // say where reels focus. Trim it only to leave footage out.
  const length = m.kind === 'video' ? m.duration || DEFAULT_LENGTH : 1.6
  drafts[m.id] = { start: 0, length, focusX: 0.5, focusY: 0.5, zoom: 1, layout: '' }
}
const draftOf = (m) => (m && drafts[m.id]) || { start: 0, length: DEFAULT_LENGTH, focusX: 0.5, focusY: 0.5, zoom: 1, layout: '' }
const guides = ref(false)

const saver = debouncedSaver((id, patch) => api.updateItem(id, patch))
// A pick is saved whole, so it's there next time and when the file goes into a reel.
const pickSaver = debouncedSaver((id) => api.savePick(id, drafts[id]).catch((e) => showFlash(e.message)))

const refreshing = ref(false)
const newCount = ref(0)

function apply(data) {
  data.media.forEach((m) => { if (!drafts[m.id]) initDraft(m) })
  media.value = data.media
  items.value = data.items
  // Archived reels aren't offered; stable order, so 1–9 keys don't move.
  allReels.value = data.reels
  reels.value = data.reels.filter((r) => !r.archivedAt).sort((a, b) => a.id - b.id)
  hasSidecar.value = data.hasSidecar
  draftAt.value = data.draftAt || null
  intent.value = data.intent || null
  content.value = data.content || null
  cover.value = data.cover ?? null
  library.value = !!data.library
  nickname.value = data.nickname || ''
}
// A nickname for this shoot or day: Home lists every named one at the top.
const nickname = ref('')
const naming = ref(false)
const nickDraft = ref('')
const nickEl = ref(null)
function startNaming() {
  nickDraft.value = nickname.value
  naming.value = true
  nextTick(() => nickEl.value?.focus())
}
async function saveNickname() {
  try {
    nickname.value = (await api.setNickname(props.name, nickDraft.value)).nickname
    naming.value = false
  } catch (e) {
    window.alert(e.message)
  }
}
const library = ref(false)   // a day in the photo library: read only, so no moving or deleting

onMounted(async () => {
  try {
    const data = await api.folder(props.name)
    apply(data)
    emit('root', data.path)
    openNewReelAfterImport()
    // The file in the address (?file=), so a refresh comes back to it.
    const at = media.value.findIndex((m) => m.file === route.query.file)
    if (at > 0) {
      selected.value = at   // before the address is written back with the first file
      nextTick(() => select(at))   // scrolls the list to it
    }
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})

// Pick up clips added to the folder since the page opened, keeping your place.
// What Check for new clips found, shown under the button for a few seconds.
const checkNote = ref('')
let checkTimer = null
function noteCheck(text) {
  checkNote.value = text
  clearTimeout(checkTimer)
  checkTimer = setTimeout(() => { checkNote.value = '' }, 5000)
}
// asked: from the Check for new clips button (say what was found), not a refresh on focus.
async function reload(asked = false) {
  if (refreshing.value || loading.value) return
  refreshing.value = true
  try {
    await Promise.all([saver.flushAll(), pickSaver.flushAll()])
    const keep = current.value?.id
    const before = new Set(media.value.map((m) => m.id))
    const data = await api.folder(props.name)
    apply(data)
    const found = data.media.filter((m) => !before.has(m.id))
    newCount.value = found.length
    const i = media.value.findIndex((m) => m.id === keep)
    selected.value = i >= 0 ? i : 0
    if (found.length) setTimeout(() => { newCount.value = 0 }, 4000)
    if (asked) {
      // Say what it found either way; a new file lands at its own time, often
      // mid-list, so go to the first of them.
      if (found.length) {
        select(media.value.findIndex((m) => m.id === found[0].id))
        noteCheck(found.length === 1 ? `1 new: ${found[0].file}` : `${found.length} new, from ${found[0].file}`)
      } else {
        noteCheck('No new clips in this folder')
      }
    }
  } catch (e) {
    showFlash(e.message)
  } finally {
    refreshing.value = false
  }
}
useRefreshOnFocus(reload)
onBeforeUnmount(() => { saver.flushAll(); pickSaver.flushAll() })

// ---------------------------------------------------------------- reordering
// Drag a file to another spot: it's taken as shot between its new
// neighbours (halfway between their times; a second past either end), so
// this order, Relay and photos matched to a recording video all follow. Its
// own time is kept: ↺ on its card puts it back.
const dragFrom = ref(null)
const dropAt = ref(null)   // { i, after }: where it would land
function dragStart(i, e) {
  dragFrom.value = i
  e.dataTransfer.effectAllowed = 'move'
  e.dataTransfer.setData('text/plain', media.value[i].file)
}
function dragOver(i, e) {
  if (dragFrom.value === null) return
  const r = e.currentTarget.getBoundingClientRect()
  dropAt.value = { i, after: e.clientY > r.top + r.height / 2 }
}
async function drop() {
  const from = dragFrom.value
  const to = dropAt.value
  dragFrom.value = dropAt.value = null
  if (from === null || !to) return
  const moving = media.value[from]
  const rest = media.value.filter((_, k) => k !== from)
  const k = to.i + (to.after ? 1 : 0) - (from < to.i + (to.after ? 1 : 0) ? 1 : 0)
  if (k === from) return
  const prev = rest[k - 1]
  const next = rest[k]
  const at = prev && next ? (prev.capturedAt + next.capturedAt) / 2 : prev ? prev.capturedAt + 1 : next.capturedAt - 1
  try {
    await api.moveInShoot(moving.id, at)
    await reload()
  } catch (e) {
    showFlash(e.message)
  }
}
async function putBack(m) {
  try {
    await api.moveInShoot(m.id, null)
    await reload()
  } catch (e) {
    showFlash(e.message)
  }
}

// ---------------------------------------------------------------- selection

// The file you're on goes in the address, so a refresh (after an update,
// say) opens it again.
watch(() => current.value?.file, (file) => {
  if (file && route.query.file !== file) router.replace({ query: { ...route.query, file } })
})

function select(i) {
  if (i < 0 || i >= media.value.length) return
  selected.value = i
  activeId.value = null
  player.reset()
  player.playhead.value = range.value.start
  const el = listEl.value?.querySelectorAll(':scope > .clip')[i]
  const list = listEl.value
  if (el && list) {
    if (el.offsetTop < list.scrollTop) list.scrollTop = el.offsetTop
    else if (el.offsetTop + el.offsetHeight > list.scrollTop + list.clientHeight)
      list.scrollTop = el.offsetTop + el.offsetHeight - list.clientHeight
  }
}

function onLoaded() {
  applyRate()
  player.seek(range.value.start)
}

watch(activeId, (id) => { if (id) player.seek(range.value.start) })

// ---------------------------------------------------------------- editing

function setRange({ start, length }) {
  const r = current.value.kind === 'video'
    ? fitRange(start, length, current.value.duration)
    : { start: 0, length: Math.max(0.2, Math.round(length * 100) / 100) }
  patchRange(r)
}

// Where the 9:16 window sits in a frame that isn't 9:16.
function setFocus({ x, y, zoom }) {
  const patch = { focusX: x, focusY: y }
  if (zoom !== undefined) patch.zoom = zoom
  patchRange(patch)
}

function setIn() {
  const r = range.value
  const end = r.start + r.length
  const t = player.playhead.value
  if (end - t >= 0.2) setRange({ start: t, length: end - t })
  else setRange({ start: t, length: r.length })
}

function setOut() {
  const r = range.value
  if (player.playhead.value - r.start >= 0.2) setRange({ start: r.start, length: player.playhead.value - r.start })
}

// ---------------------------------------------------------------- highlights
// Moments marked on a clip (saved on it, so every reel of it uses them: a
// Relay's stretches of a long clip sit on them). Until a long clip has any,
// it shows the moments reels would focus on instead (suggested, from how much
// moves), and how much of it reels want (Less / Normal / More).

const AMOUNTS = [
  { v: -1, label: 'Less', hint: 'Fewer stretches of this clip in a reel' },
  { v: 0, label: 'Normal', hint: 'As many stretches as its length gets' },
  { v: 1, label: 'More', hint: 'Good footage: twice the stretches, and more suggested moments' },
]
const pins = computed(() => (current.value?.kind === 'video' ? current.value.highlights || [] : []))
const isLong = computed(() => current.value?.kind === 'video' && current.value.duration >= LONG_CLIP)
const suggestedOf = reactive({})   // mediaId -> suggested moments; null while measuring
const suggested = computed(() => (isLong.value && !pins.value.length ? suggestedOf[current.value.id] || [] : []))
const measuringMoments = computed(() => isLong.value && suggestedOf[current.value.id] === null)

async function loadMoments(m) {
  if (!m || m.kind !== 'video' || m.duration < LONG_CLIP || suggestedOf[m.id] !== undefined) return
  suggestedOf[m.id] = null
  try {
    suggestedOf[m.id] = (await api.moments(m.id)).suggested
  } catch {
    suggestedOf[m.id] = []
  }
}
watch(current, loadMoments, { immediate: true })

const pinSaver = debouncedSaver((id, patch) => api.saveHighlights(id, patch.highlights, patch.amount)
  .catch((e) => showFlash(e.message)), 300)
onBeforeUnmount(() => pinSaver.flushAll())
function savePins(m = current.value) {
  m.highlights = [...(m.highlights || [])].sort((a, b) => a - b)
  pinSaver.queue(m.id, { highlights: [...m.highlights], amount: m.amount || 0 })
}
// Watching faster to find the moments: 1×, 2× or 4×, remembered.
const RATES = [1, 2, 4]
const rate = ref(RATES.includes(Number(localStorage.getItem('shootRate'))) ? Number(localStorage.getItem('shootRate')) : 1)
function applyRate() {
  const v = player.video.value
  if (v) { v.defaultPlaybackRate = rate.value; v.playbackRate = rate.value }
}
// The toggle (and S): 2×, then 4×, then back to normal.
const nextRate = () => setRate(RATES[(RATES.indexOf(rate.value) + 1) % RATES.length])
function setRate(r) {
  rate.value = r
  try { localStorage.setItem('shootRate', String(r)) } catch {}
  applyRate()
}
watch(() => player.video.value, applyRate)
// A key press lands a moment after what you reacted to; sped up, that's
// more of the clip, so a sped-up highlight goes back by the extra.
const REACTION = 0.3   // seconds

// H: mark where the playhead is. Nothing else moves; the video keeps playing.
function addPin() {
  const m = current.value
  if (m?.kind !== 'video') return
  const back = player.playing.value ? REACTION * (rate.value - 1) : 0
  const t = Math.round(Math.max(0, player.playhead.value - back) * 100) / 100
  if (pins.value.some((x) => Math.abs(x - t) < 0.25)) return
  m.highlights = [...pins.value, t]
  savePins()
  showFlash(`★ ${fmtTime(t)}`)
}
const jumpTo = (t) => player.seek(t)
function movePin(i, t) {
  const m = current.value
  m.highlights[i] = Math.min(Math.max(t, 0), m.duration)
}
function removePin(i) {
  current.value.highlights.splice(i, 1)
  savePins()
  pinSel.value = -1
}
// The ★ being edited (its index in the clip's highlights; -1: none).
const pinSel = ref(-1)
watch(() => current.value?.id, () => { pinSel.value = -1 })
function pickPin(i) {
  pinSel.value = pinSel.value === i ? -1 : i
  if (pins.value[i] !== undefined) jumpTo(pins.value[i])
}
// After a change the list is sorted again: keep editing the same ★.
function setPin(i, t) {
  const m = current.value
  t = Math.round(Math.min(Math.max(t, 0), m.duration) * 100) / 100
  m.highlights[i] = t
  savePins()
  pinSel.value = m.highlights.indexOf(t)
  jumpTo(t)
}
function playAround(t) {
  jumpTo(Math.max(0, t - 2))
  player.video.value?.play?.().catch(() => {})
}
const nudgePin = (i, d) => setPin(i, pins.value[i] + d)
const pinToPlayhead = (i) => setPin(i, player.playhead.value)
function dropPin(i) {
  const t = pins.value[i]
  savePins()
  pinSel.value = current.value.highlights.indexOf(t)
}
// Add at the playhead; one already there (within a moment) is picked instead.
function addPinHere() {
  const near = pins.value.findIndex((x) => Math.abs(x - player.playhead.value) < 0.25)
  if (near >= 0) { pinSel.value = near; return }
  const before = new Set(pins.value)
  addPin()
  pinSel.value = pins.value.findIndex((x) => !before.has(x))
}
// The suggested moments, kept as highlights to change from there.
function keepSuggested() {
  current.value.highlights = [...suggested.value]
  savePins()
}
async function setAmount(v) {
  const m = current.value
  m.amount = v
  savePins()
  await pinSaver.flushAll()
  delete suggestedOf[m.id]   // more or fewer suggested
  loadMoments(m)
}

// ---------------------------------------------------------------- layout

// For landscape footage (a timelapse): crop it, or show it whole over a blurred copy.
const LAYOUTS = [
  { v: 'fill', label: 'Fill', hint: 'Crops to fit. Drag the window to reframe, corners to zoom.' },
  { v: 'blur', label: 'Blur', hint: 'The whole frame, with a blurred copy filling the top and bottom.' },
]
function setLayout(v) {
  patchRange({ layout: v === 'fill' ? '' : v })
}
// A change to a saved part saves to it; else it's the file's pick, kept for next time.
function patchRange(patch) {
  if (active.value) {
    Object.assign(active.value, patch)
    saver.queue(active.value.id, patch)
  } else {
    const m = current.value
    if (!drafts[m.id]) initDraft(m)
    Object.assign(drafts[m.id], patch)
    kept.add(m.id)
    pickSaver.queue(m.id, {})
  }
}

// Back to the default selection, forgetting the pick.
async function resetPick() {
  const m = current.value
  await pickSaver.flushAll()
  try {
    await api.deletePick(m.id)
    initDraft({ ...m, pick: null })
    m.pick = null
    player.seek(range.value.start)
  } catch (e) {
    showFlash(e.message)
  }
}

// ---------------------------------------------------------------- tagging

async function tag(reel) {
  const m = current.value
  if (m.kind === 'photo') {
    const existing = partsOf(m.id).find((p) => p.reelId === reel.id)
    if (existing) return untag(existing)
  }
  const r = draftOf(m)
  try {
    const item = await api.addItem(reel.id, {
      mediaId: m.id, start: r.start, length: r.length, focusX: r.focusX, focusY: r.focusY, zoom: r.zoom || 1,
      ...(m.kind === 'video' ? { layout: r.layout || '' } : {}),
    })
    items.value.push(item)
    showFlash(`Added to ${reel.name}`)
  } catch (e) {
    showFlash(e.message)
  }
}

async function untag(part) {
  await api.deleteItem(part.id)
  items.value = items.value.filter((p) => p.id !== part.id)
  if (activeId.value === part.id) activeId.value = null
}

// The reels this shoot's files are in, the latest added to first: where the
// next part almost always goes. Every other reel is a search away (ReelPicker).
const shootReels = computed(() => {
  const last = new Map()
  for (const p of items.value) last.set(p.reelId, Math.max(last.get(p.reelId) ?? -1, p.id))
  return reels.value.filter((r) => last.has(r.id)).sort((a, b) => last.get(b.id) - last.get(a.id))
})
// Every reel, most recently edited first (the server's order), for typing to find.
const pickable = computed(() => allReels.value.filter((r) => !r.archivedAt))
const picker = ref(null)
// From the picker: add, never take away (a photo's chip toggles; this doesn't).
function addTo(reel) {
  const m = current.value
  if (m.kind === 'photo' && partsOf(m.id).some((p) => p.reelId === reel.id)) return showFlash(`Already in ${reel.name}`)
  tag(reel)
}

async function newReelAndTag(typed = '') {
  const name = typed || window.prompt('Name the new reel')
  if (!name?.trim()) return
  try {
    const r = await api.createReel(name.trim())
    reels.value.push({ id: r.id, name: r.name })
    allReels.value.unshift({ id: r.id, name: r.name })
    await tag(r)
  } catch (e) {
    showFlash(e.message)
  }
}

// ---------------------------------------------------------------- weave

// Files that just came in from Downloads (Home passes them along), and the
// offer to weave them: worth it for two or more videos, or one of 15s or more
// (its first and second 15 seconds are already different moments).
const imported = ref(window.history.state?.imported || null)
const offer = computed(() => {
  if (!imported.value?.length) return null
  if (intent.value && intent.value.style !== 'weave') return null   // brought in for another kind of reel
  const mine = media.value.filter((m) => imported.value.includes(m.file))
  const vids = mine.filter((m) => m.kind === 'video')
  const long = vids.filter((m) => m.duration >= 15).length
  if (vids.length < 2 && !long) return null
  return { videos: vids.length, long, photos: mine.length - vids.length }
})
function dismissOffer() {
  imported.value = null
  window.history.replaceState({ ...window.history.state, imported: null }, '')
}
function weave() {
  // history state has to be plain data, not Vue's reactive copy
  router.push({ path: `/weave/${encodeURIComponent(props.name)}`,
                state: { imported: imported.value ? [...imported.value] : null } })
}

// Making a reel from this folder: NewReelDialog asks its name and style,
// starting from what the shoot was brought in for (its intent) if anything,
// and a length suggested from how much footage there is.
const makingReel = ref(false)

// ---------------------------------------------------------------- phones
// Under 860px wide the list gives way to a strip of thumbnails under the
// preview, and the preview is kept short enough for the strip to show.
const NARROW = '(max-width: 860px)'
const narrow = ref(window.matchMedia(NARROW).matches)
const viewH = ref(window.innerHeight)
const onResize = () => { narrow.value = window.matchMedia(NARROW).matches; viewH.value = window.innerHeight }
onMounted(() => window.addEventListener('resize', onResize))
onBeforeUnmount(() => window.removeEventListener('resize', onResize))
const phoneCap = computed(() => (narrow.value ? Math.max(260, Math.round(viewH.value * 0.52)) : 0))
const stripEl = ref(null)
// The file you're on stays in the middle of the strip.
watch([selected, stripEl], () => nextTick(() => {
  const strip = stripEl.value
  const tile = strip?.children[selected.value]
  if (!tile) return
  strip.scrollTo({ left: tile.offsetLeft - (strip.clientWidth - tile.clientWidth) / 2, behavior: 'smooth' })
}))

// ---------------------------------------------------------------- pick for a reel
// The files picked for a reel (media ids), kept for this shoot while the tab
// is open, so looking closer at one and coming back keeps them.
const choosing = ref(false)
const pickKey = () => `picked:${props.name}`
const chosen = ref(new Set((() => { try { return JSON.parse(sessionStorage.getItem(pickKey()) || '[]') } catch { return [] } })()))
watch(chosen, (v) => { try { sessionStorage.setItem(pickKey(), JSON.stringify([...v])) } catch {} })
// Only files still here count (one moved or deleted since drops out).
watch(media, (list) => {
  const ids = new Set(list.map((m) => m.id))
  if ([...chosen.value].some((id) => !ids.has(id))) chosen.value = new Set([...chosen.value].filter((id) => ids.has(id)))
})
function startChoosing() {
  player.video.value?.pause?.()
  choosing.value = true
  window.scrollTo({ top: 0 })
}
function toggleChosen(id) {
  const next = new Set(chosen.value)
  next.has(id) ? next.delete(id) : next.add(id)
  chosen.value = next
}
// The quick picks add to what's picked: All, Videos, Photos, Not in a reel yet.
function chooseWhere(test) {
  chosen.value = new Set([...chosen.value, ...media.value.filter(test).map((m) => m.id)])
}
const clearChosen = () => { chosen.value = new Set() }
function lookAt(i) {
  choosing.value = false
  nextTick(() => select(i))
}
const pickCounts = computed(() => {
  const picked = media.value.filter((m) => chosen.value.has(m.id))
  const videos = picked.filter((m) => m.kind === 'video')
  const photos = picked.length - videos.length
  const secs = videos.reduce((a, m) => a + (m.duration || 0), 0)
  const bits = []
  if (videos.length) bits.push(`${videos.length} video${videos.length === 1 ? '' : 's'} (${fmtDuration(secs)})`)
  if (photos) bits.push(`${photos} photo${photos === 1 ? '' : 's'}`)
  return { line: bits.join(' · '), allVideos: media.value.some((m) => m.kind === 'video'),
           allPhotos: media.value.some((m) => m.kind === 'photo') }
})
// New reel, from just these: its suggested length is worked out for them.
const makingFromPicks = ref(false)
const pickedContent = ref(null)
const loadingPicks = ref(false)
async function makeFromPicks() {
  loadingPicks.value = true
  try {
    pickedContent.value = await api.pickedContent(props.name, [...chosen.value])
  } catch {
    pickedContent.value = null
  } finally {
    loadingPicks.value = false
  }
  makingFromPicks.value = true
}
const intent = ref(null)      // { style, target, albumLink, source } (Import from Google Photos)
// The shoot's cover: reels made from here open on a few seconds of it (a
// teaser), and it plays in its own place too. One per shoot.
const cover = ref(null)
async function toggleCover() {
  try {
    const r = await api.setCover(props.name, cover.value === current.value.id ? null : current.value.id)
    cover.value = r.cover
    showFlash(r.cover ? 'Cover set: new reels from this shoot open with it' : 'No cover')
  } catch (e) {
    showFlash(e.message)
  }
}
// Import more from Google Photos, into this shoot; then its new files show up.
const addingFromGoogle = ref(false)
function addedFromGoogle() {
  addingFromGoogle.value = false
  reload()
}
const content = ref(null)     // { videoSeconds, photoCount, suggestedTarget }
const contentSummary = computed(() => contentLine(content.value))
// Straight from Import from Google Photos: New reel opens, set up from the
// intent (a Weave goes by the offer below instead). Once.
function openNewReelAfterImport() {
  if (!window.history.state?.newReel) return
  window.history.replaceState({ ...window.history.state, newReel: false }, '')
  if (intent.value && intent.value.style !== 'weave' && media.value.length) makingReel.value = true
}

// ---------------------------------------------------------------- moving

// Pick files in the list, then move them to another shoot folder (say, after
// importing a day into the wrong one), or delete accidental ones (to the Trash).
const picking = ref(false)
const picked = ref(new Set())   // media ids
const moving = ref(false)
const deleting = ref(false)
const deletedCount = ref(0)     // after a delete
const movedTo = ref(null)       // { folder, count } after a move

function startPicking(files) {
  // Straight after an import, those files; else the clip you're on.
  const ids = files ? media.value.filter((m) => files.includes(m.file)).map((m) => m.id) : [current.value?.id]
  picked.value = new Set(ids.filter(Boolean))
  picking.value = true
  movedTo.value = null
  deletedCount.value = 0
}
function stopPicking() {
  picking.value = false
  picked.value = new Set()
}
function togglePick(id) {
  const s = new Set(picked.value)
  s.has(id) ? s.delete(id) : s.add(id)
  picked.value = s
}
const pickAll = (on) => { picked.value = new Set(on ? media.value.map((m) => m.id) : []) }

async function moved(r) {
  moving.value = false
  stopPicking()
  if (imported.value) dismissOffer()
  if (r.emptied) {
    // Nothing left here: go to where everything went.
    router.replace(`/shoot/${encodeURIComponent(r.folder)}`)
    return
  }
  movedTo.value = { folder: r.folder, count: r.moved.length }
  await reload()
}

async function deleted(r) {
  deleting.value = false
  stopPicking()
  if (imported.value) dismissOffer()
  if (r.emptied) {
    router.replace('/')   // nothing left in this folder
    return
  }
  movedTo.value = null
  deletedCount.value = r.deleted.length
  await reload()
}

let flashTimer
function showFlash(text) {
  flash.value = text
  clearTimeout(flashTimer)
  flashTimer = setTimeout(() => { flash.value = '' }, 2000)
}

// ---------------------------------------------------------------- keyboard

function onKey(e) {
  if (e.target.closest('input, select, textarea') || e.metaKey || e.ctrlKey || e.altKey || !current.value || choosing.value) return
  const k = e.key
  const video = current.value.kind === 'video'
  if (k === ' ') player.playPart()
  else if (k === 'Enter') player.toggle()
  else if ((k === 'i' || k === 'I') && video) setIn()
  else if ((k === 'o' || k === 'O') && video) setOut()
  else if ((k === 'h' || k === 'H') && video) addPin()
  else if ((k === 's' || k === 'S') && video) nextRate()
  else if (k === 'ArrowDown') select(selected.value + 1)
  else if (k === 'ArrowUp') select(selected.value - 1)
  else if (k === 'ArrowLeft' && video) { setRange({ ...range.value, start: range.value.start - (e.shiftKey ? 1 : 0.1) }); player.seek(range.value.start) }
  else if (k === 'ArrowRight' && video) { setRange({ ...range.value, start: range.value.start + (e.shiftKey ? 1 : 0.1) }); player.seek(range.value.start) }
  else if (k === 'Escape') picking.value ? stopPicking() : (activeId.value = null)
  else if (k === 'g' || k === 'G') guides.value = !guides.value
  else if (/^[1-9]$/.test(k) && !active.value && shootReels.value[Number(k) - 1]) tag(shootReels.value[Number(k) - 1])
  else if ((k === 'a' || k === 'A') && !active.value) picker.value?.focus()
  else return
  e.preventDefault()
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<style scoped>
.stagewrap { position: relative; }

/* ---- Highlights ---- */
.hl { margin-top: 14px; display: flex; flex-direction: column; gap: 6px; }
.hlhead { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.hlhead h3 { margin: 0; font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); flex: 1; }
.hlrow { border: 1px solid var(--line); border-radius: 10px; background: var(--paper); overflow: hidden; }
.hlrow.on { border-color: #f2c94c; box-shadow: 0 0 0 1px #f2c94c; }
.hlrow.ghost { border-style: dashed; }
.hlmain {
  display: flex; align-items: center; gap: 12px; width: 100%; padding: 6px 10px 6px 6px;
  border: 0; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer;
}
.hlmain img { width: 64px; height: 40px; object-fit: cover; border-radius: 6px; flex: none; background: var(--forest); }
.hlt { font-family: ui-monospace, monospace; font-size: 16px; font-weight: 700; flex: 1; }
.star { color: #f2c94c; }
.hlgo { font-size: 12px; }
.hledit { display: flex; flex-direction: column; gap: 8px; padding: 4px 10px 10px; }
.nudges { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.nudges .btn { padding: 10px 0; font-size: 15px; font-family: ui-monospace, monospace; }
.hlacts { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
.btn.danger { color: var(--danger); border-color: var(--danger); }
.hlnote { margin: 2px 0 0; }
.hlkeep { align-self: flex-start; }
@media (max-width: 640px) {
  .hladd { flex: 1 0 100%; justify-content: center; padding: 10px; font-size: 15px; }
  .hladd kbd { display: none; }
  .hlacts .btn { flex: 1; padding: 9px 6px; }
  .hlacts .spacer { display: none; }
}

/* ---- Nickname ---- */
.nickbtn {
  border: 0; background: none; color: var(--muted); font-size: 16px; cursor: pointer; padding: 2px 4px;
  vertical-align: middle;
}
.nickbtn:hover { color: var(--forest); }
.nickhint { font-size: 13px; font-weight: 600; }
.nickdate { margin: 0; font-size: 13px; color: var(--muted); }
.nickform { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.nickform input {
  flex: 1; min-width: 180px; font: inherit; font-size: 18px; font-weight: 600; padding: 6px 10px;
  border: 1px solid var(--sage); border-radius: 8px; background: var(--paper); color: inherit;
}

/* ---- Phones: a strip of the shoot's files under the preview ---- */
.stripnav, .strip, .stripnote { display: none; }
@media (max-width: 860px) {
  .workspace { gap: 0; margin-top: 8px; }
  .cliplist:not(.pickingfiles) { display: none; }
  .preview-col { gap: 8px; }
  .guides-toggle { order: 9; }
  .stripnav { display: flex; align-items: center; gap: 8px; }
  .where { flex: 1; text-align: center; font-size: 14px; }
  .navbtn {
    width: 40px; height: 36px; border-radius: 10px; border: 1px solid var(--line);
    background: var(--paper); color: inherit; font-size: 22px; line-height: 1; cursor: pointer;
  }
  .navbtn:disabled { opacity: 0.35; }
  .strip {
    display: flex; gap: 6px; overflow-x: auto; scroll-snap-type: x proximity; padding: 2px 0 6px; min-width: 0;
    margin: 0 -16px; padding-left: 16px; padding-right: 16px; scrollbar-width: none;
  }
  .strip::-webkit-scrollbar { display: none; }
  .stile {
    position: relative; flex: none; width: 68px; aspect-ratio: 3 / 4; padding: 0; border: 0;
    border-radius: 8px; overflow: hidden; background: var(--forest); cursor: pointer; scroll-snap-align: center;
    outline: 3px solid transparent; outline-offset: -3px; opacity: 0.75; transition: opacity 0.12s;
  }
  .stile img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .stile.on { outline-color: var(--sage); opacity: 1; }
  .stile.more { display: grid; place-items: center; font-size: 22px; color: var(--sage); background: transparent; border: 1px dashed var(--line); opacity: 1; }
  .slen {
    position: absolute; left: 3px; bottom: 3px; font-size: 10px; font-weight: 600; padding: 0 4px;
    border-radius: 999px; background: rgb(31 42 31 / 72%); color: var(--on-media);
  }
  .sdots { position: absolute; right: 3px; top: 3px; display: flex; gap: 2px; }
  .sdots i { width: 7px; height: 7px; border-radius: 50%; border: 1px solid rgb(255 255 255 / 70%); }
  .stripnote { display: block; margin: 0; font-size: 12px; }
}
/* Phones: a smaller heading, the buttons side by side */
@media (max-width: 640px) {
  .headbar { gap: 8px; }
  .headbar .title { min-width: 0; }
  .headbar h1 { font-size: 20px; }
  .headbar .title p { font-size: 13px; }
  .headbar .btn { font-size: 14px; padding: 6px 10px; }
  .libnote { flex-basis: 100%; font-size: 12px; }
}

/* ---- Pick for a reel ---- */
.pickfor.active { outline: 2px solid var(--sage); outline-offset: 1px; }
.choose { padding-bottom: 96px; }
.choosehead { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; margin: 4px 0 12px; }
.choosehead p { margin: 0; }
.quick { display: flex; flex-wrap: wrap; gap: 6px; }
.quick .chip {
  border: 1px solid var(--line); background: var(--paper); color: inherit; font: inherit; font-size: 13px;
  padding: 5px 12px; border-radius: 999px; cursor: pointer;
}
.quick .chip:disabled { opacity: 0.5; cursor: default; }
.tilegrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 8px; }
.ptile {
  position: relative; aspect-ratio: 3 / 4; border-radius: 10px; overflow: hidden; cursor: pointer;
  background: var(--forest); outline: 3px solid transparent; outline-offset: -3px;
  -webkit-tap-highlight-color: transparent; user-select: none; transition: outline-color 0.1s;
}
.ptile img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.12s, opacity 0.12s; }
.ptile.on { outline-color: var(--sage); }
.ptile.on img { transform: scale(0.94); border-radius: 6px; }
.check {
  position: absolute; top: 8px; right: 8px; width: 26px; height: 26px; border-radius: 50%;
  display: grid; place-items: center; font-weight: 800; font-size: 15px;
  border: 2px solid rgb(255 255 255 / 85%); background: rgb(0 0 0 / 25%); color: var(--on-sage);
}
.ptile.on .check { background: var(--sage); border-color: var(--sage); }
.look {
  position: absolute; top: 8px; left: 8px; width: 28px; height: 28px; border-radius: 50%; border: 0;
  background: rgb(31 42 31 / 65%); color: var(--on-media); font-size: 14px; cursor: pointer;
}
.len, .at {
  position: absolute; bottom: 8px; font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 999px;
  background: rgb(31 42 31 / 72%); color: var(--on-media);
}
.len { left: 8px; }
.at { right: 8px; }
.dots { position: absolute; left: 8px; bottom: 30px; display: flex; gap: 3px; }
.dots i { width: 9px; height: 9px; border-radius: 50%; border: 1px solid rgb(255 255 255 / 70%); }
.choosebar {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 5; display: flex; align-items: center; gap: 10px;
  padding: 12px 24px calc(12px + env(safe-area-inset-bottom)); background: var(--paper);
  border-top: 1px solid var(--line); box-shadow: 0 -4px 16px rgb(0 0 0 / 18%);
}
.choosebar .sum { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.choosebar .sum small { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 640px) {
  .choose { margin: 0 -16px; padding-bottom: 100px; }
  .tilegrid { grid-template-columns: repeat(3, 1fr); gap: 4px; }
  .ptile { border-radius: 6px; }
  .check { top: 5px; right: 5px; width: 24px; height: 24px; }
  .look { top: 5px; left: 5px; width: 26px; height: 26px; }
  .len { left: 4px; bottom: 4px; font-size: 10px; padding: 1px 5px; }
  .at { display: none; }
  .dots { left: 5px; bottom: 24px; }
  .hideonphone { display: none; }
  .choosebar { padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); }
}
.pickbar .btn.danger { color: var(--danger); border-color: var(--danger); }
.chips { display: flex; gap: 8px; flex-wrap: wrap; }
.chips + .reelpicker { margin-top: 10px; }
.btn.ghost { border-style: dashed; opacity: 0.8; }
.speed {
  font: 600 12px ui-monospace, monospace; padding: 2px 8px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--sage); background: transparent; color: var(--forest); opacity: 0.75;
}
.speed:hover { opacity: 1; }
.speed.on { background: var(--forest); color: #f2c94c; border-color: var(--forest); opacity: 1; }
.moments-hint { font-size: 12px; margin: 4px 0 8px; }
.amount { margin-bottom: 8px; }
.hint { font-size: 12px; margin: 8px 0 0; }
.count {
  font-size: 11px; font-weight: 700; padding: 1px 7px; border-radius: 999px;
  background: var(--forest); color: var(--cream);
}
.key { opacity: 0.55; }
.justin { margin: 6px 0 0; font-size: 14px; }
.title .content { margin: 2px 0 0; font-size: 13px; color: var(--forest); font-weight: 600; }
.title a { text-decoration: underline; }
.justin a { font-weight: 600; text-decoration: underline; }
.pickbar {
  display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 8px; margin-bottom: 4px;
  border-radius: 8px; background: var(--sage-soft); font-size: 13px; position: sticky; top: 0; z-index: 1;
}
.pickbox { accent-color: var(--forest); width: 18px; height: 18px; margin: 0; pointer-events: none; }
.link {
  border: 0; background: none; padding: 0; color: var(--forest); font-weight: 600;
  cursor: pointer; font-size: inherit; text-decoration: underline; text-underline-offset: 2px;
}
.kept { margin: 0; font-size: 12px; flex-basis: 100%; }
.flash { margin: 10px 0 0; font-size: 13px; color: var(--forest); }
.editing {
  margin: -16px 0 18px; padding: 8px 12px; border-left: 4px solid; background: var(--paper);
  border-radius: 6px; font-size: 14px; display: flex; align-items: center; gap: 10px;
}
.partrow { display: flex; align-items: center; gap: 10px; padding: 6px 4px; border-radius: 6px; }
.partrow.activepart { background: var(--sage-soft); }
.partrow .sw { width: 12px; height: 12px; border-radius: 50%; flex: none; }
.reelname { font-weight: 600; text-decoration: underline; text-decoration-color: var(--line); }
.clip.dragging { opacity: 0.4; }
.clip.drop-before { box-shadow: inset 0 3px 0 var(--sage); }
.clip.drop-after { box-shadow: inset 0 -3px 0 var(--sage); }
.unmove {
  border: 1px solid var(--line); background: transparent; color: inherit; border-radius: 999px;
  width: 26px; height: 26px; cursor: pointer; font-size: 14px; line-height: 1;
}
.unmove:hover { border-color: var(--sage); }
.coverrow { display: flex; align-items: center; gap: 10px; margin-top: 10px; flex-wrap: wrap; }
.checknote { margin: 2px 4px 6px; font-size: 12px; text-align: center; }
.libnote { font-size: 13px; align-self: center; }
</style>
