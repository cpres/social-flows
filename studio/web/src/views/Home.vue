<template>
  <main class="page">
    <p v-if="error" class="notice">{{ error }}</p>
    <p v-else-if="loading" class="muted">Reading your footage…</p>

    <template v-else>
      <div class="head">
        <h1>Reels</h1>
        <p class="muted">Concepts you're building. Tag parts of any clip or photo into them.</p>
      </div>
      <div class="grid">
        <!-- Weave wizards left part way: pick up where you were. Editing a
             reel's weave isn't a reel of its own: it shows on that reel. -->
        <RouterLink
          v-for="d in newDrafts" :key="`${d.folder}|${d.reelId}`" class="card draft"
          :to="{ path: `/weave/${encodeURIComponent(d.folder)}`, query: d.reelId ? { reel: d.reelId } : {} }"
        >
          <div class="cover">
            <img v-if="d.cover" :src="api.thumb(d.cover.folder, d.cover.name, d.cover.start, 640)" loading="lazy" alt="" />
            <div v-else class="empty">empty</div>
            <span class="badge draftbadge">Draft</span>
          </div>
          <div class="meta">
            <h2>Weave · {{ folderTitle(d.folder) }}</h2>
            <p class="muted">
              Step {{ d.step }} of 4 · {{ d.clips }} clip{{ d.clips === 1 ? '' : 's' }} · saved {{ savedAt(d.updatedAt) }}
            </p>
          </div>
        </RouterLink>
        <RouterLink v-for="r in shownReels" :key="r.id" :to="`/reel/${r.id}`" class="card" :class="{ archived: r.archivedAt }">
          <div class="cover">
            <button
              class="archive" @click.prevent.stop="setArchived(r, !r.archivedAt)"
              :title="r.archivedAt ? 'Bring this reel back' : 'Archive: off this page, kept (Archived shows it again)'"
            >{{ r.archivedAt ? 'Unarchive' : 'Archive' }}</button>
            <img v-if="r.cover" :src="api.thumb(r.cover.folder, r.cover.name, r.cover.start, 640)" loading="lazy" alt="" />
            <div v-else class="empty">empty</div>
            <span class="badge">{{ fmtTime(r.totalLength) }}</span>
            <span class="swatch" :style="{ background: reelColor(r.id) }"></span>
            <span v-if="editing(r)" class="badge draftbadge" title="You started editing this reel's weave and haven't saved it yet">Editing weave</span>
          </div>
          <div class="meta">
            <h2>{{ r.name }}</h2>
            <p class="muted">
              {{ r.itemCount }} part{{ r.itemCount === 1 ? '' : 's' }}<template v-if="editing(r)">
                · weave edit not saved yet ({{ savedAt(editing(r).updatedAt) }})</template>
            </p>
          </div>
        </RouterLink>
        <button class="card new" @click="makingReel = true" v-if="!showArchived">
          <span class="plus">+</span>
          <span>New reel</span>
        </button>
      </div>
      <button v-if="archivedCount" class="link archivedtoggle" @click="showArchived = !showArchived">
        {{ showArchived ? 'Hide archived reels' : `Archived reels (${archivedCount})` }}
      </button>

      <div class="head shoots">
        <h1>Days</h1>
        <p class="muted" v-if="dayTotal">{{ dayTotal }} day{{ dayTotal === 1 ? '' : 's' }}</p>
        <div class="actions">
          <button class="refresh inline" @click="load" :disabled="refreshing">
            ↻ {{ refreshing ? 'Checking…' : 'Refresh' }}
          </button>
          <button class="btn primary import" @click="importing = true">
            ⇣ Import from Downloads
            <span class="count" v-if="waiting" :title="`${waiting} new from today`">{{ waiting }}</span>
          </button>
          <button class="btn import" @click="fromGoogle = true" title="Pick photos and videos (an album's, say) in Google Photos">
            ⇣ Google Photos
          </button>
        </div>
      </div>
      <p v-if="!days.length && !others.length && !loadingDays" class="notice">
        No days in <code>{{ root }}</code> yet. AirDrop clips from your phone and
        <button class="link" @click="importing = true">import them</button>, or make a folder per
        shoot (e.g. <code>2026-09-24</code>) and drop the clips in.
      </p>

      <!-- The folders you've named, to go straight back to them. -->
      <section v-if="named.length" class="named">
        <h2 class="namedhead">★ Named <span class="muted">· {{ named.length }}</span></h2>
        <div class="namedrow">
          <RouterLink
            v-for="d in named" :key="d.name" :to="`/shoot/${encodeURIComponent(d.name)}`" class="ncard"
          >
            <div class="ncover">
              <img v-if="d.first" :src="api.thumb(d.name, d.first.name, d.first.t, 480)" loading="lazy" alt="" />
            </div>
            <b class="nname">{{ d.nickname }}</b>
            <small class="muted">{{ /^\d{4}-/.test(d.name) ? monthDay(d.date) : d.name }} · {{ d.clipCount + d.photoCount }} files</small>
          </RouterLink>
        </div>
      </section>

      <!-- Every day, newest first, a page at a time as you scroll. Each row
           shows the day's first and last shot, and what's in it. -->
      <section v-for="m in months" :key="m.key" class="month">
        <h2 class="monthhead">
          {{ m.title }} <span class="muted">· {{ m.days.length }}{{ m.more ? '+' : '' }} day{{ m.days.length === 1 && !m.more ? '' : 's' }}</span>
        </h2>
        <RouterLink
          v-for="d in m.days" :key="d.name"
          :to="`/shoot/${encodeURIComponent(d.name)}`" class="day"
        >
          <div class="shots" :class="{ one: !d.last }">
            <div v-for="(s, i) in [d.first, d.last].filter(Boolean)" :key="i" class="shot">
              <img :src="api.thumb(d.name, s.name, s.t, 480)" loading="lazy" alt="" />
              <span class="cap">{{ i ? 'last' : (d.last ? 'first' : '') }}<template v-if="s.at">{{ (i || d.last) ? ' · ' : '' }}{{ clockTime(s.at) }}</template></span>
              <span v-if="s.kind === 'video'" class="play">▶</span>
            </div>
            <div v-if="!d.first" class="shot empty">empty</div>
          </div>
          <div class="info">
            <div class="col when">
              <span class="dnum">{{ dayNum(d.date) }}</span>
              <span class="dname">
                <b>{{ weekday(d.date) }}</b>
                <span class="muted">{{ monthDay(d.date) }}</span>
              </span>
              <span v-if="d.nickname" class="label nick">★ {{ d.nickname }}</span>
              <span v-if="d.label" class="label">{{ d.label }}</span>
            </div>
            <div class="col">
              <span class="k">Footage</span>
              <span class="v">
                {{ d.clipCount }} clip{{ d.clipCount === 1 ? '' : 's' }}<template v-if="d.photoCount"> · {{ d.photoCount }} photo{{ d.photoCount === 1 ? '' : 's' }}</template>
              </span>
              <span class="muted" v-if="d.totalDuration">{{ fmtDuration(d.totalDuration) }} of video</span>
            </div>
            <div class="col" v-if="d.first && d.last">
              <span class="k">Shot</span>
              <span class="v">{{ clockTime(d.first.at) }} – {{ clockTime(d.last.at) }}</span>
              <span class="muted">{{ spanOf(d) }}</span>
            </div>
            <div class="col" v-if="d.usedCount">
              <span class="k">In reels</span>
              <span class="v used">{{ d.usedCount }} file{{ d.usedCount === 1 ? '' : 's' }}</span>
            </div>
            <span class="chev" aria-hidden="true">›</span>
          </div>
        </RouterLink>
      </section>
      <div ref="sentinel" class="sentinel">
        <p v-if="loadingDays" class="muted">Loading more days…</p>
        <p v-else-if="dayError" class="notice">{{ dayError }} <button class="link" @click="more">Try again</button></p>
      </div>

      <template v-if="others.length">
        <h2 class="monthhead">Other folders</h2>
        <RouterLink
          v-for="d in others" :key="d.name"
          :to="`/shoot/${encodeURIComponent(d.name)}`" class="day small"
        >
          <div class="shots one">
            <div class="shot"><img :src="api.thumb(d.name, d.first.name, d.first.t, 480)" loading="lazy" alt="" /></div>
          </div>
          <div class="info">
            <div class="col when"><b class="fname">{{ d.name }}</b></div>
            <div class="col">
              <span class="k">Footage</span>
              <span class="v">{{ d.clipCount }} clip{{ d.clipCount === 1 ? '' : 's' }}<template v-if="d.photoCount"> · {{ d.photoCount }} photo{{ d.photoCount === 1 ? '' : 's' }}</template></span>
            </div>
            <span class="chev" aria-hidden="true">›</span>
          </div>
        </RouterLink>
      </template>
    </template>
    <NewReelDialog v-if="makingReel" :folders="folders" @close="makingReel = false" />
    <ImportDialog
      v-if="importing" :folders="writable" :root="root"
      @close="importing = false" @imported="imported"
    />
    <GooglePhotosImport
      v-if="fromGoogle" :folders="writable" :root="root"
      @close="fromGoogle = false" @imported="importedFromGoogle"
    />
  </main>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import GooglePhotosImport from '../components/GooglePhotosImport.vue'
import ImportDialog from '../components/ImportDialog.vue'
import NewReelDialog from '../components/NewReelDialog.vue'
import { useRefreshOnFocus } from '../refresh'
import { clockTime, fmtDuration, fmtTime, folderTitle, reelColor, savedAt } from '../time'

const emit = defineEmits(['root'])
const router = useRouter()
const folders = ref([])
const reels = ref([])
// Archived reels are off the page until asked for; then they're all that's shown.
const showArchived = ref(false)
const archivedCount = computed(() => reels.value.filter((r) => r.archivedAt).length)
const shownReels = computed(() => reels.value.filter((r) => !r.archivedAt === !showArchived.value))
const drafts = ref([])   // Weave wizards left part way
const newDrafts = computed(() => drafts.value.filter((d) => !d.reelId))
const editing = (r) => drafts.value.find((d) => d.reelId === r.id)
const root = ref('')
const error = ref('')
const loading = ref(true)
// Imports go into shoot folders of their own, never a library day (read only).
const writable = computed(() => folders.value.filter((f) => !f.library))

const refreshing = ref(false)
const importing = ref(false)
const fromGoogle = ref(false)
const waiting = ref(0)   // photos and videos from today in Downloads, not yet imported

// ---- Days: a page at a time as the list scrolls ----------------------------
const days = ref([])
const others = ref([])
const named = ref([])   // folders with a nickname, newest first
const dayTotal = ref(0)
const nextOffset = ref(0)   // null: every day is loaded
const loadingDays = ref(false)
const dayError = ref('')
const sentinel = ref(null)
const PAGE = 12

// Newest first; on one day, the plain date before a named shoot.
const dayOrder = (a, b) => (b.date + (b.label ? '0' : '1')).localeCompare(a.date + (a.label ? '0' : '1'))

async function more() {
  if (loadingDays.value || nextOffset.value === null) return
  loadingDays.value = true
  dayError.value = ''
  try {
    const r = await api.days(nextOffset.value, PAGE)
    const seen = new Set(days.value.map((d) => d.name))
    days.value = [...days.value, ...r.days.filter((d) => !seen.has(d.name))]
    if (nextOffset.value === 0) { others.value = r.others; named.value = r.named || [] }
    dayTotal.value = r.total
    nextOffset.value = r.next
    if (r.error) error.value = r.error
  } catch (e) {
    dayError.value = `Couldn't load more days: ${e.message}`
  } finally {
    loadingDays.value = false
  }
  // Still on screen (a tall window, or a short page): keep going.
  requestAnimationFrame(() => { if (sentinelVisible) more() })
}

// Refresh: the newest page again, merged in (new days at the top, counts
// brought up to date), without losing how far down the list you are.
async function refreshDays() {
  if (nextOffset.value === 0 && !days.value.length) return more()
  try {
    const r = await api.days(0, PAGE)
    const fresh = new Map(r.days.map((d) => [d.name, d]))
    const kept = days.value.filter((d) => !fresh.has(d.name))
    days.value = [...kept, ...r.days].sort(dayOrder)
    others.value = r.others
    named.value = r.named || []
    if (r.total !== dayTotal.value && nextOffset.value !== null) nextOffset.value += r.total - dayTotal.value
    dayTotal.value = r.total
  } catch { /* the next scroll tries again */ }
}

let observer = null
let sentinelVisible = false
onMounted(() => {
  observer = new IntersectionObserver(([e]) => {
    sentinelVisible = e.isIntersecting
    if (sentinelVisible) more()
  }, { rootMargin: '1200px 0px' })
})
// The sentinel only exists once the page has loaded.
const watchSentinel = () => requestAnimationFrame(() => { if (sentinel.value && observer) observer.observe(sentinel.value) })
onBeforeUnmount(() => observer?.disconnect())

// Grouped by month, each with its own heading.
const months = computed(() => {
  const out = []
  for (const d of days.value) {
    const key = d.date.slice(0, 7)
    if (out.at(-1)?.key !== key) {
      const [y, m] = key.split('-').map(Number)
      out.push({ key, title: new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' }), days: [] })
    }
    out.at(-1).days.push(d)
  }
  // The last month shown may go on past what's loaded.
  if (out.length && nextOffset.value !== null) out.at(-1).more = true
  return out
})

const asDate = (iso) => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d) }
const dayNum = (iso) => asDate(iso).getDate()
const weekday = (iso) => asDate(iso).toLocaleDateString(undefined, { weekday: 'long' })
const monthDay = (iso) => asDate(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
function spanOf(d) {
  const mins = Math.round((d.last.at - d.first.at) / 60)
  if (mins < 1) return 'all at once'
  if (mins < 60) return `over ${mins} min`
  const h = Math.floor(mins / 60), m = mins % 60
  return `over ${h}h${m ? ` ${m}m` : ''}`
}

async function load() {
  if (refreshing.value) return
  refreshing.value = true
  refreshDays()
  try {
    const data = await api.home()
    folders.value = data.folders
    reels.value = data.reels
    drafts.value = data.drafts || []
    root.value = data.root
    error.value = data.error || ''
    emit('root', data.root)
    checkDownloads()
  } catch (e) {
    error.value = `Couldn't reach the server: ${e.message}`
  } finally {
    loading.value = false
    refreshing.value = false
    watchSentinel()
  }
}
onMounted(load)
useRefreshOnFocus(load)

async function checkDownloads() {
  try {
    const r = await api.importList()
    const songs = (r.songs || []).filter((f) => f.day === r.today && !f.inShelf).length
    waiting.value = (r.days.find((d) => d.day === r.today)?.new || 0) + songs
  } catch {
    waiting.value = 0
  }
}

// The shoot page offers to weave what just came in.
function imported(r) {
  importing.value = false
  router.push({ path: `/shoot/${encodeURIComponent(r.folder)}`, state: { imported: r.imported } })
}

// From Google Photos: the shoot opens New reel, set up for the kind of reel
// it was brought in for (its intent, kept with the shoot).
function importedFromGoogle(r) {
  fromGoogle.value = false
  router.push({ path: `/shoot/${encodeURIComponent(r.folder)}`, state: { imported: r.imported, newReel: true } })
}

async function setArchived(r, archived) {
  try {
    await api.updateReel(r.id, { archived })
    r.archivedAt = archived ? Date.now() / 1000 : null
    if (!archivedCount.value) showArchived.value = false
  } catch (e) {
    window.alert(e.message)
  }
}

// A new reel: NewReelDialog asks its name, its footage (a shoot) and its style.
const makingReel = ref(false)
</script>

<style scoped>
.page { max-width: 1280px; margin: 0 auto; padding: 32px 24px 64px; }
.head { display: flex; align-items: baseline; gap: 16px; margin-bottom: 16px; flex-wrap: wrap; }
.head.shoots { margin-top: 44px; }
.actions { display: flex; gap: 8px; margin-left: auto; flex-wrap: wrap; align-items: center; }
.refresh.inline { width: auto; margin: 0; }
.import { display: inline-flex; align-items: center; gap: 8px; }
.import .count {
  background: var(--sage); color: var(--on-sage); border-radius: 999px; font-size: 12px;
  font-weight: 700; padding: 0 7px; min-width: 20px; text-align: center;
}
.link {
  border: 0; background: none; padding: 0; color: var(--forest); font-weight: 600; cursor: pointer;
  text-decoration: underline; text-underline-offset: 2px;
}
h1 { margin: 0; font-size: 26px; color: var(--forest); }
.head p { margin: 0; }
.notice { background: var(--paper); border: 1px solid var(--line); border-radius: var(--radius); padding: 16px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 20px; }
.card {
  background: var(--paper); border-radius: var(--radius); overflow: hidden;
  box-shadow: var(--shadow); transition: transform 0.15s, box-shadow 0.15s; text-align: left;
}
.card:hover { transform: translateY(-2px); box-shadow: 0 6px 24px rgb(31 42 31 / 14%); }
.card.new {
  border: 2px dashed var(--sage); background: transparent; box-shadow: none; cursor: pointer;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
  min-height: 190px; color: var(--forest); font-weight: 600;
}
.plus { font-size: 34px; line-height: 1; }
.cover { position: relative; aspect-ratio: 4 / 5; background: var(--forest); }
.cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.empty { display: grid; place-items: center; height: 100%; color: var(--sage); }
.badge {
  position: absolute; right: 8px; bottom: 8px; font-size: 12px; font-weight: 600;
  background: rgb(31 42 31 / 75%); color: var(--on-media); padding: 2px 8px; border-radius: 999px;
}
.badge.used { right: auto; left: 8px; background: var(--sage); color: var(--on-sage); }
.card.draft { outline: 2px dashed var(--sage); outline-offset: -2px; }
.badge.draftbadge { top: 8px; bottom: auto; right: auto; left: 8px; background: var(--sage); color: var(--on-sage); }
.archive {
  position: absolute; top: 8px; right: 8px; z-index: 1; border: 0; cursor: pointer;
  font-size: 12px; font-weight: 600; padding: 2px 9px; border-radius: 999px;
  background: rgb(31 42 31 / 75%); color: var(--on-media); opacity: 0; transition: opacity 0.15s;
}
.card:hover .archive, .archive:focus-visible { opacity: 1; }
.card.archived { opacity: 0.7; }
.card.archived .archive { opacity: 1; }
.archivedtoggle { margin-top: 14px; }
.swatch { position: absolute; left: 0; right: 0; bottom: 0; height: 4px; }
.meta { padding: 12px 14px 14px; }
h2 { margin: 0 0 4px; font-size: 17px; }
.meta p { margin: 0; font-size: 13px; }

/* ---- Named ---- */
.named { margin-bottom: 18px; }
.namedhead { margin: 0 0 10px; font-size: 15px; font-weight: 700; color: var(--forest); }
.namedhead .muted { font-weight: 500; font-size: 13px; }
.namedrow {
  display: flex; gap: 12px; overflow-x: auto; padding: 2px 2px 8px; scroll-snap-type: x proximity;
  scrollbar-width: thin;
}
.ncard {
  flex: none; width: 150px; display: flex; flex-direction: column; gap: 3px; color: inherit;
  text-decoration: none; scroll-snap-align: start;
}
.ncover { aspect-ratio: 4 / 5; border-radius: 10px; overflow: hidden; background: var(--forest); box-shadow: var(--shadow); }
.ncover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.nname { font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 4px; }
.ncard small { font-size: 12px; }
.label.nick { font-size: 14px; }

/* ---- Days ---- */
.month { margin-bottom: 8px; }
.monthhead {
  position: sticky; top: 0; z-index: 2; margin: 0; padding: 14px 2px 10px;
  font-size: 15px; font-weight: 700; color: var(--forest); background: var(--cream);
}
.monthhead .muted { font-weight: 500; font-size: 13px; }
.day {
  display: grid; grid-template-columns: auto 1fr; gap: 20px; align-items: stretch;
  padding: 12px; margin-bottom: 12px; background: var(--paper); border-radius: var(--radius);
  box-shadow: var(--shadow); color: inherit; text-decoration: none;
  transition: box-shadow 0.15s, transform 0.15s;
}
.day:hover { transform: translateY(-1px); box-shadow: 0 6px 24px rgb(31 42 31 / 14%); }
.shots { display: grid; grid-template-columns: repeat(2, 200px); gap: 6px; }
.shots.one { grid-template-columns: 406px; }
.day.small .shots.one { grid-template-columns: 120px; }
.shot {
  position: relative; aspect-ratio: 4 / 5; overflow: hidden; border-radius: 8px; background: var(--forest);
}
.shots.one .shot { aspect-ratio: 406 / 250; }
.day.small .shots.one .shot { aspect-ratio: 4 / 5; }
.shot img { width: 100%; height: 100%; object-fit: cover; display: block; }
.shot.empty { display: grid; place-items: center; color: var(--sage); }
.cap {
  position: absolute; left: 6px; bottom: 6px; font-size: 11px; font-weight: 600;
  background: rgb(31 42 31 / 72%); color: var(--on-media); padding: 1px 7px; border-radius: 999px;
}
.cap:empty { display: none; }
.play {
  position: absolute; right: 6px; top: 6px; font-size: 10px; width: 20px; height: 20px;
  display: grid; place-items: center; border-radius: 50%;
  background: rgb(31 42 31 / 72%); color: var(--on-media);
}
.info {
  display: grid; grid-template-columns: minmax(150px, 1.3fr) repeat(3, minmax(110px, 1fr)) 20px;
  gap: 16px; align-content: center; min-width: 0;
}
.col { display: flex; flex-direction: column; gap: 3px; min-width: 0; font-size: 14px; }
.col .k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
.col .v { font-weight: 600; }
.col .muted { font-size: 13px; }
.v.used { color: var(--forest); }
.when { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 4px 12px; }
.dnum { font-size: 40px; font-weight: 700; line-height: 1; color: var(--forest); min-width: 1.3em; }
.dname { display: flex; flex-direction: column; }
.dname b { font-size: 16px; }
.label {
  flex-basis: 100%; font-size: 13px; font-weight: 600; color: var(--forest);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.fname { font-size: 16px; }
.chev { grid-column: -2; align-self: center; font-size: 28px; color: var(--muted); }
.sentinel { min-height: 40px; padding: 8px 0 24px; text-align: center; }

/* Narrower: the information stacks beside the shots. */
@media (max-width: 1000px) {
  .info { grid-template-columns: 1fr; gap: 10px; align-content: center; }
  .chev { display: none; }
}
/* Phones: the two shots side by side, taking most of the row. */
@media (max-width: 640px) {
  .page { padding: 16px 12px 48px; }
  .head { gap: 10px; }
  .actions { margin-left: 0; width: 100%; }
  .actions .btn { flex: 1; justify-content: center; }
  .actions .refresh.inline { flex-basis: 100%; }
  .grid { grid-template-columns: repeat(2, 1fr); gap: 12px; }
  .day { gap: 12px; padding: 8px; grid-template-columns: 62% 1fr; }
  .shots { grid-template-columns: 1fr 1fr; gap: 4px; }
  .shot { aspect-ratio: 3 / 4; }
  .shots.one { grid-template-columns: 1fr; }
  .shots.one .shot { aspect-ratio: 3 / 2; }
  .day.small { grid-template-columns: 90px 1fr; }
  .day.small .shots.one { grid-template-columns: 1fr; }
  .day.small .shots.one .shot { aspect-ratio: 4 / 5; }
  .cap { font-size: 10px; left: 4px; bottom: 4px; padding: 1px 5px; }
  .dnum { font-size: 30px; }
  .ncard { width: 112px; }
  .namedrow { margin: 0 -12px; padding: 2px 12px 8px; }
  .dname b { font-size: 14px; }
  .col { font-size: 13px; }
  .col .muted { font-size: 12px; }
}
</style>
