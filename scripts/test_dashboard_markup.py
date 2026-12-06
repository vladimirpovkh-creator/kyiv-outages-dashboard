"""Regression checks for static dashboard markup and schedule visibility."""
import pathlib
import unittest

HTML = (pathlib.Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")

class DashboardChecks(unittest.TestCase):
    def test_unpublished_tomorrow_is_hidden(self):
        self.assertIn('if(slots(rows[tomorrow]?.["GPV"+q.value]))days.push([tomorrow,"Завтра"]);', HTML)
        self.assertNotIn('days=[[dstr(now),"Сьогодні"],[dstr(now.getTime()+86400000),"Завтра"]]', HTML)

    def test_labels(self):
        self.assertIn('<div class="label">Факт</div>', HTML)
        self.assertIn('<h2>Фактичний стан світла · Петропавлівська Борщагівка</h2>', HTML)
        self.assertNotIn('Факт · ЖК «Форум Празький»', HTML)

    def test_svitlobot_map(self):
        self.assertIn('src="https://svitlobot.in.ua/map?lat=50.434465&amp;lng=30.337877&amp;zoom=14"', HTML)
        self.assertIn('Мапа та дані — <a href="https://svitlobot.in.ua/"', HTML)
        self.assertNotIn('open_popup_channel_link=svitlobot_daniya', HTML)

    def test_map_has_no_duplicate_power_status(self):
        for fragment in (
            'id="forumActual"',
            'id="forumState"',
            'id="forumDuration"',
            'id="forumFreshness"',
            'Мапа СвітлоБота · Петропавлівська Борщагівка',
            'el("forumState")',
            'el("forumDuration")',
            'el("forumFreshness")',
        ):
            self.assertNotIn(fragment, HTML)

    def test_last_known_status_shows_uncertainty(self):
        self.assertIn('data.last_known_state', HTML)
        self.assertIn('data.last_known_changed_at', HTML)
        self.assertIn('Останній стан: ', HTML)
        self.assertIn('Не підтверджено · ', HTML)

    def test_top_fact_allows_24h_old_confirmation(self):
        self.assertNotIn("now-t<24*3600000", HTML)
        self.assertNotIn("now-t<12*3600000", HTML)
        self.assertIn("now-c<30*60000", HTML)

    def test_top_fact_still_works(self):
        self.assertIn('id="forumTopState"', HTML)
        self.assertIn('id="forumTopDuration"', HTML)
        self.assertIn('el("forumTopState").textContent=is52?state', HTML)
        self.assertIn('data/forum-prazkyi-status.json', HTML)

    def test_power_on_typography_moderate_and_cards_equal_height(self):
        self.assertIn(".stats > .panel{align-self:stretch!important;height:100%}", HTML)
        self.assertIn(".stats .actual-card.power-on .metric-caption{font-size:clamp(17px,2.5vw,22px)!important", HTML)
        self.assertIn("@media(max-width:600px){.stats .actual-card.power-on .metric-caption{font-size:clamp(16px,4vw,19px)!important}}", HTML)
        self.assertIn('classList.toggle("power-on",is52&&active&&data.state==="on")', HTML)

    def test_hide_duration_for_power_on_over_24h(self):
        self.assertIn('data.state==="on"&&now-t>=24*3600000?"":', HTML)
        self.assertIn('const duration=active?', HTML)
        self.assertIn('el("forumTopDuration").textContent=is52?duration', HTML)

    def test_archive_52_historical_telegram_stats(self):
        self.assertIn('className="ranking-fact"', HTML)
        self.assertIn('if(r.group==="5.2"){const fact=', HTML)
        self.assertIn('Фактично світла не було ', HTML)
        self.assertIn('в середньому ', HTML)
        self.assertIn('formatActualDuration(off/archiveDates.length)', HTML)
        self.assertNotIn('n(on/archiveDates.length)', HTML)
        self.assertNotIn(' · було "+n(on)', HTML)
        self.assertIn('data/forum-prazkyi-actual-history.json?t=', HTML)
        self.assertIn('setInterval(loadForumHistory,30*60*1000)', HTML)
        self.assertIn('archiveDates=dates;', HTML)
        self.assertIn('Світла не було ', HTML)
        self.assertIn('id="forumTopState"', HTML)
        self.assertNotIn('id="archiveInfo"', HTML)

    def test_archive_period_controls_and_shared_dates(self):
        for fragment in (
            'id="archivePeriod"',
            '<option value="all">Весь архів</option>',
            '<option value="7">Останні 7 днів</option>',
            '<option value="14">Останні 14 днів</option>',
            '<option value="custom">Власний період</option>',
            'id="archiveFrom" type="date"',
            'id="archiveTo" type="date"',
            'periodCustom.hidden=periodSelect.value!=="custom"',
            'available.slice(-Number(periodSelect.value))',
            'available.filter(d=>d>=periodFrom.value&&d<=periodTo.value)',
            'archiveDates=dates;',
            'periodSelect.addEventListener("change",updateArchiveRanking)',
        ):
            self.assertIn(fragment, HTML)
        self.assertIn('const d=archiveDates.map(date=>h.days[date])', HTML)
        self.assertIn('const dates=archiveDates.map(date=>({date,...h.days[date]}))', HTML)

    def test_actual_outages_use_hours_and_minutes(self):
        self.assertIn('function formatActualDuration(hours){const minutes=Math.round(Number(hours)*60)', HTML)
        self.assertIn('String(m).padStart(2,"0")+" хв"', HTML)
        for field in ('off_hours', 'on_hours', 'unknown_hours'):
            self.assertIn('formatActualDuration(d.' + field + ')', HTML)
            self.assertIn('formatActualDuration(sum("' + field + '"))', HTML)
        self.assertIn('formatActualDuration(sum("day_hours"))', HTML)
        self.assertIn('formatActualDuration(off)', HTML)
        self.assertNotIn('minimumFractionDigits:2,maximumFractionDigits:2', HTML)

    def test_countdown_retains_date_matched_schedule(self):
        self.assertIn("if(!a||!Number.isFinite(scheduleStamp)||now.getTime()<scheduleStamp)", HTML)
        self.assertIn("a=arr(slots)", HTML)
        self.assertIn("slots=current?.[date]?.['GPV'+queue.value]", HTML)
        self.assertIn("approximate=now.getTime()-scheduleStamp>6*3600000", HTML)
        self.assertIn("approximate?' (орієнтовно)':''", HTML)
        self.assertNotIn("if(!a||!sourceVerified||Date.now()>validUntil)", HTML)

    def test_schedule_freshness_warnings(self):
        self.assertIn('age>6*3600000?"Застарілий резервний графік', HTML)
        self.assertIn('age>3600000?"Резервний графік · давно не перевірявся', HTML)
        self.assertIn("scheduleStamp=stamp", HTML)
        self.assertIn("scheduleStamp=null", HTML)

    def test_existing_components(self):
        for section in ('id="dailySchedules"', 'id="archiveTitle"', 'data/forum-prazkyi-status.json'):
            self.assertIn(section, HTML)

if __name__ == "__main__":
    unittest.main()
