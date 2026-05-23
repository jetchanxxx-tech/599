(function () {
    if (window.__monitorInstalled) return;
    window.__monitorInstalled = true;
    window._capturedEvents = [];

    var _seenMsgIds = {};
    var _initDone = false;

    function pollNuxtStore() {
        try {
            var nuxt = window.$nuxt;
            if (!nuxt || !nuxt.$store) return;

            var football = nuxt.$store.state.football;
            if (!football) return;

            var events = null;
            if (football.liveInfo && football.liveInfo.matchInfo && football.liveInfo.matchInfo.matchLive) {
                events = football.liveInfo.matchInfo.matchLive;
            } else if (football.textLiveData && football.textLiveData.length > 0) {
                events = football.textLiveData;
            }

            if (!events || events.length === 0) return;

            // On first run, mark all existing events as seen
            if (!_initDone) {
                for (var i = 0; i < events.length; i++) {
                    _seenMsgIds[events[i].msgId] = true;
                }
                _initDone = true;
                return;
            }

            // Emit only events with unseen msgId
            for (var i = 0; i < events.length; i++) {
                var evt = events[i];
                if (evt && evt.msgText && !_seenMsgIds[evt.msgId]) {
                    _seenMsgIds[evt.msgId] = true;
                    window._capturedEvents.push({
                        msgId: evt.msgId,
                        msgText: evt.msgText,
                        time: evt.time || "",
                        homeScore: evt.homeScore,
                        guestScore: evt.guestScore,
                        code: evt.code,
                        color: evt.color,
                        clock: new Date().toLocaleTimeString(),
                    });
                }
            }
        } catch (e) {}
    }

    setInterval(pollNuxtStore, 300);
})();
