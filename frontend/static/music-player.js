function createAshleyMusic({element, get, post, say, greet}) {
 const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'America/Sao_Paulo';
 const plain = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  .toLowerCase().replace(/^(?:ashley|ashen)[, ]+/, '').trim().replace(/[.!?]+$/, '');
 const videoId = /^[A-Za-z0-9_-]{11}$/;
 const panel = element('musicPlayer'), frame = element('musicPlayerFrame');
 const status = element('musicStatus'), list = element('musicPlaylistList');
 const offer = element('musicOffer');
 let api, player, active, pending, queue = [], generation = 0, ready = false;
 let accountId, choosingTrack, eligible = false;

 function apiReady() {
  if (window.YT?.Player) return Promise.resolve(window.YT);
  if (!api) api = new Promise((resolve, reject) => {
   const script = document.createElement('script');
   script.src = 'https://www.youtube.com/iframe_api';
   const previous = window.onYouTubeIframeAPIReady;
   const timeout = setTimeout(() => fail(), 12000);
   function fail() {
    clearTimeout(timeout);
    script.remove();
    window.onYouTubeIframeAPIReady = previous;
    reject(Error('O player não carregou. Tente novamente.'));
   }
   script.onerror = fail;
   window.onYouTubeIframeAPIReady = () => {
    clearTimeout(timeout);
    window.onYouTubeIframeAPIReady = previous;
    resolve(window.YT);
    previous?.();
   };
   document.head.appendChild(script);
  }).catch(error => {
   api = null;
   throw error;
  });
  return api;
 }

 function controls() {
  const hasTrack = Boolean(active);
  element('musicTransport').hidden = !hasTrack;
  element('musicPause').disabled = !ready || active?.paused;
  element('musicResume').disabled = !ready || !active?.paused;
  element('musicSkip').disabled = !hasTrack && !queue.length;
  element('musicSave').disabled = !hasTrack;
  element('musicLike').disabled = !active?.record || active?.liked === true;
  element('musicLike').setAttribute('aria-pressed', String(active?.liked === true));
 }

 function clearTrack() {
  ready = false;
  active = null;
  player?.destroy();
  player = null;
  frame.replaceChildren();
  element('musicTrack').hidden = true;
  controls();
 }

 function setPending(answer, yes, label, display = true) {
  pending = yes;
  offer.hidden = false;
  element('musicOfferText').textContent = display ? answer : '';
  element('musicAccept').textContent = label;
  if (display) say(answer);
 }

 function dismiss() {
  pending = null;
  offer.hidden = true;
 }

 async function accept() {
  const action = pending;
  dismiss();
  if (action) await action();
 }

 async function log(current, action) {
  return post('/music/events', {playback_id: current.id, action, track: current.track, timezone: zone});
 }

 function onPlaying(current) {
  if (active !== current) return;
  current.paused = false;
  status.textContent = '';
  if (!current.record) current.record = log(current, 'played').then(result => {
   current.event = result;
   return result;
  }).catch(() => {
   current.record = null;
   if (active === current) status.textContent = 'Não foi possível registrar esta escuta.';
  });
  controls();
 }

 async function askAfter(current) {
  const response = await current.record;
  if (!response?.answer || active !== current) return false;
  if (response.milestone) {
   await respond({answer: response.answer, milestone_track: current.track});
  } else if (response.new) {
   setPending(response.answer, async () => {
    await markLiked(current);
    await openPlaylists(current.track);
   }, 'Salvar');
  }
  return Boolean(response.new || response.milestone);
 }

 async function advance(allowSkipped = false) {
  const turn = ++generation;
  clearTrack();
  panel.hidden = false;
  status.textContent = 'Buscando a próxima faixa…';
  while (turn === generation && queue.length) {
   const next = queue.shift();
   const result = await post('/music/resolve', {track: next, allow_skipped: allowSkipped});
   if (turn !== generation) return;
   if (!result.track || !videoId.test(result.track.video_id)) continue;
   const track = result.track;
   const current = {track, id: crypto.randomUUID(), paused: false};
   active = current;
   const cover = element('musicCover');
   cover.src = 'https://i.ytimg.com/vi/' + track.video_id + '/hqdefault.jpg';
   element('musicTitle').textContent = track.title;
   element('musicArtist').textContent = track.artist || 'Artista não identificado';
   element('musicTrack').hidden = false;
   controls();
   const yt = await apiReady();
   if (turn !== generation) return;
   const iframe = document.createElement('iframe');
   const params = new URLSearchParams({enablejsapi: '1', autoplay: '1', playsinline: '1', origin: location.origin});
   iframe.src = 'https://www.youtube.com/embed/' + track.video_id + '?' + params;
   iframe.title = track.artist ? track.title + ' — ' + track.artist : track.title;
   iframe.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
   iframe.allowFullscreen = true;
   iframe.referrerPolicy = 'strict-origin-when-cross-origin';
   frame.replaceChildren(iframe);
   player = new yt.Player(iframe, {events: {
    onReady() {
     if (active !== current) return;
     ready = true;
     status.textContent = '';
     controls();
    },
    onStateChange(event) {
     if (active !== current) return;
     if (event.data === yt.PlayerState.PLAYING) onPlaying(current);
     if (event.data === yt.PlayerState.PAUSED) {
      current.paused = true;
      controls();
     }
     if (event.data === yt.PlayerState.ENDED) {
      current.paused = true;
      controls();
      void askAfter(current).catch(report).finally(() => {
       if (active === current && queue.length) {
        void advance().catch(report);
       }
      });
     }
    },
    onAutoplayBlocked() {
     if (active !== current) return;
     current.paused = true;
     status.textContent = 'Selecione Continuar para iniciar a reprodução.';
     controls();
    },
    onError() {
     if (active !== current) return;
     if (queue.length) {
      void advance().catch(report);
     } else {
      clearTrack();
      status.textContent = 'Este vídeo está indisponível no player da Axyntora.';
     }
    }
   }});
   return;
  }
  if (turn === generation) status.textContent = 'Não há outras faixas disponíveis para tocar aqui.';
 }

 function start(tracks, allowSkipped = false) {
  dismiss();
  queue = [...tracks];
  return advance(allowSkipped);
 }

 function pause() {
  if (ready && active && !active.paused) player.pauseVideo();
 }

 function resume() {
  dismiss();
  if (!ready || !active) return;
  if (active.paused && player.getPlayerState() === window.YT.PlayerState.ENDED && queue.length) {
   void advance().catch(report);
  } else {
   player.playVideo();
  }
 }

 async function skip() {
  const current = active;
  dismiss();
  if (!current) return;
  pause();
  await current.record;
  await log(current, 'skipped');
  if (current !== active) return;
  if (queue.length) {
   await advance();
  } else {
   ++generation;
   clearTrack();
   status.textContent = 'Faixa pulada.';
  }
 }

 async function markLiked(current) {
  if (await current?.record) {
   await log(current, 'liked');
   current.liked = true;
   if (current === active) controls();
  }
 }

 function report(error) {
  panel.hidden = false;
  status.textContent = error.message || 'Não foi possível concluir a ação musical.';
 }

 function button(text, click) {
  const item = document.createElement('button');
  item.className = 'action';
  item.type = 'button';
  item.textContent = text;
  item.onclick = () => Promise.resolve().then(click).catch(report);
  return item;
 }

 async function saveTo(name, track) {
  const response = await post('/music/playlists/tracks', {name, track});
  say(response.answer);
  choosingTrack = null;
  list.hidden = true;
 }

 async function openPlaylists(track = null) {
  choosingTrack = track;
  const {playlists} = await get('/music/playlists');
  if (choosingTrack !== track) return;
  panel.hidden = false;
  list.hidden = false;
  list.replaceChildren();
  const heading = document.createElement('h3');
  heading.textContent = track ? 'Salvar em uma playlist' : 'Minhas Playlists';
  list.append(heading);
  for (const playlist of playlists) {
   const row = document.createElement('div');
   row.className = 'music-playlist-row';
   if (videoId.test(playlist.cover)) {
    const img = document.createElement('img');
    img.src = 'https://i.ytimg.com/vi/' + playlist.cover + '/mqdefault.jpg';
    img.alt = '';
    row.append(img);
   } else {
    const icon = document.createElement('span');
    icon.className = 'music-cover-placeholder';
    icon.textContent = '♫';
    icon.setAttribute('aria-hidden', 'true');
    row.append(icon);
   }
   const label = document.createElement('span');
   label.textContent = playlist.name + ' · ' + playlist.count + (playlist.count === 1 ? ' música' : ' músicas');
   row.append(label);
   const action = button(track ? 'Salvar' : 'Ouvir', () =>
    track ? saveTo(playlist.name, track) : start(playlist.tracks));
   action.disabled = !track && !playlist.count;
   row.append(action);
   list.append(row);
  }
  list.append(button('Fechar lista', () => { choosingTrack = null; list.hidden = true; }));
 }

 async function respond(data) {
  if (!eligible || !data.answer) return false;
  if (data.offer) {
   setPending(data.answer, () => start(data.offer.tracks), 'Ouvir agora');
  } else if (data.confirm_track) {
   setPending(data.answer, () => start([data.confirm_track], true), 'Tocar mesmo assim');
  } else if (data.milestone_track) {
   setPending(data.answer, () => command('Cria uma playlist nesse estilo', false, data.milestone_track),
    'Criar playlist');
  } else {
   say(data.answer, !(data.queue || data.play));
   if (data.queue || data.play) await start(data.queue || data.play.tracks);
   if (data.show_playlists) await openPlaylists();
   if (data.choose_playlist) await openPlaylists(active?.track || null);
   if (data.playlist) {
    choosingTrack = null;
    list.hidden = true;
   }
  }
  return true;
 }

 async function command(message, forced = false, current = choosingTrack || active?.track) {
  return respond(await post('/music/command', {message, timezone: zone, current, forced_music: forced}));
 }

 async function input(message, forced = false) {
  if (!eligible) return false;
  const words = plain(message);
  if (/^(?:por favor[, ]+)?(?:procure|pesquise) no youtube\s/.test(words)) return false;
  if (pending && /^(?:sim|pode|pode sim|quero|bora|claro|pode tocar|pode criar|sim por favor)$/.test(words)) {
   await accept();
   return true;
  }
  if (pending && /^(?:nao|agora nao|nao obrigado|depois)$/.test(words)) {
   dismiss();
   return true;
  }
  if (active && /^(?:pausa|pause|pausar)(?: (?:a musica|o video))?$/.test(words)) {
   pause();
   return true;
  }
  if (active && /^(?:continua|continue|continuar|retoma|retome|volta|volte)(?: (?:a musica|o video))?$/.test(words)) {
   resume();
   return true;
  }
  if (active && /^(?:(?:nao gostei(?: dessa)?)(?:,? (?:pula|pule))?|(?:pula|pule|pular)(?: (?:essa|a musica|a faixa))?)$/.test(words)) {
   await skip();
   return true;
  }
  if (active && /^(?:gostei(?: dessa| da musica)?|adorei(?: essa)?)$/.test(words)) {
   await markLiked(active);
   status.textContent = 'Gostei registrado.';
   return true;
  }
  if (choosingTrack) {
   const {playlists} = await get('/music/playlists');
   const key = words.replace(/^(?:na |em )?(?:playlist )?/, '');
   const match = playlists.find(playlist => plain(playlist.name) === key);
   if (match) {
    await saveTo(match.name, choosingTrack);
    return true;
   }
  }
  if (forced || /^(?:(?:por favor[, ]+)?(?:toque|toca|tocar|play|reproduza|reproduzir|coloque|coloca|quero ouvir|procure no youtube|pesquise no youtube)\s|(?:cria|crie|criar|monta|monte|faz|faca) (?:uma |a )?playlist\b|(?:salva|salve|salvar) (?:essa|esta|isso|a faixa|a musica)\b|.*(?:mais ouvi|mais ouvidas|minhas playlists))/.test(words)) {
   return command(message, forced);
  }
  if (active) pause();
  return false;
 }

 function close() {
  ++generation;
  queue = [];
  choosingTrack = null;
  list.hidden = true;
  clearTrack();
  panel.hidden = !eligible;
  status.textContent = '';
 }

 async function welcome(profile) {
  if (accountId === profile.user_id) return;
  accountId = profile.user_id;
  eligible = profile.age_group === 'adult';
  close();
  dismiss();
  if (!eligible) return;
  try {
   const data = await get('/music/suggestion?timezone=' + encodeURIComponent(zone));
   if (accountId !== profile.user_id || !data.answer) return;
   greet(data.answer);
   setPending(data.answer, () => start(data.offer.tracks), 'Ouvir agora', false);
  } catch {
   // O cumprimento padrão continua disponível se a sugestão estiver indisponível.
  }
 }

 element('musicAccept').onclick = () => accept().catch(report);
 element('musicDecline').onclick = dismiss;
 element('musicPause').onclick = pause;
 element('musicResume').onclick = resume;
 element('musicSkip').onclick = () => skip().catch(report);
 element('musicLike').onclick = () => markLiked(active).catch(report);
 element('musicSave').onclick = () => openPlaylists(active?.track).catch(report);
 element('musicLists').onclick = () => openPlaylists().catch(report);
 element('musicCreate').onclick = () => {
  const name = window.prompt('Dê um nome à playlist. Você também pode deixar em branco para a Ashley escolher.');
  if (name !== null) command(name.trim() ? 'Cria uma playlist "' + name.replace(/["“”]/g, '') + '"' :
   'Cria uma playlist').catch(report);
 };
 element('closeMusicPlayer').onclick = close;
 controls();
 return {input, welcome, close, respond};
}
