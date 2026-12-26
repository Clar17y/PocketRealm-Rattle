// Node 24. The pinned expedition themes in the numbering of realm/raidfight.
import {pinned, shared} from '../../inventory/pinned.mjs';

export async function themes(game) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const {urls, close} = pinned(game, {
    shared,
    themes:['packages/shared/src/constants/expeditionDefinitions.ts',
      '0da8159fff86d619dc5c6d2ad8938d72410e9a463174fc75888e125c67ed5864'],
    deeds:['packages/shared/src/constants/bossTemplateDefinitions.ts',
      'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  }, {'./gameConstants':'shared'});
  const {EXPEDITION_THEMES} = await import(urls.themes);
  const {BOSS_ACTION_DEFINITIONS:registry} = await import(urls.deeds).finally(close);
  // Codes 0 to 7 as the room generator counts them.
  const rows = theme => [...theme.trash, ...theme.elites, theme.miniBoss, theme.regularAdd, theme.casterAdd,
    theme.finalBoss.mob];
  // Codes 0 to 6, then the three patterns of the final boss.
  const patterns = theme => [...rows(theme).slice(0, 7).map(mob => mob.actionTemplate),
    theme.finalBoss.phase1, theme.finalBoss.phase2, theme.finalBoss.phase3];
  // What enemies can do, in the order of its first use.
  const ids = [...new Set(EXPEDITION_THEMES.flatMap(t => patterns(t).flat().map(step => step.actionId)))];
  return {themes:EXPEDITION_THEMES, registry, rows, patterns, ids};
}
