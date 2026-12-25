# Build a combat template

[Launch the game](../README.md#build-and-launch) · [Learn actions](../talents/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Open **Hunt → Preview templates** or **Talents → Combat templates**. Your first saved template becomes active. Characters with no saved template have an implicit Light Attack. Saving a template costs no turns.

## Try a conditional action

1. Create a template named **Patrol** with Normal Attack. Select **Save template**.
2. Under **Add a step**, choose Heavy Attack as the normal action. Open **Conditional action**. Choose **Resource below**, **Stamina** and a threshold of **50**. Set **Then use** to Defend.
3. Save the step. Its normal choice costs 35 stamina. The condition switches to Defend below half stamina. Outside that condition, a character who cannot afford the selected action also defends.
4. Use **Up** or **Down** to swap neighbors. **Edit step** changes one step. The last step cannot be removed. You can create another rotation and choose **Make active** to switch.

The preview evaluates each step with your current HP, stamina and mana. It spends nothing and does not simulate a fight. Active effects and potion inventory can change a real decision. [Direct hunts](../tactics/README.md) and [ambushes](../ambushes/README.md) use the active rotation. Each new opponent on a journey starts at step one. [Site rooms](../siteplay/README.md) use it as well.

## Conditions and talents

You can choose a resource above or below a percentage. Other conditions test whether a named buff or debuff is present or absent, whether any debuff is present, or whether the character takes magic damage over time. The name must match the effect exactly. A condition needs a second action. Set both menus to **None** to remove the rule.

The editor lists twelve base actions and the actions you learned in the [talent trees](../talents/README.md). A reset can leave a locked action in a saved template. Its affected choice then previews as Defend. You can rename or activate the template. Every slot edit must leave all its choices available. Relearn a talent, replace a single locked step, or use **Replace all steps** to start the rotation again.

A free character can create five templates. An active Champion can create twenty. Losing Champion status preserves the existing library. Before you can delete a template, another one must be active. Each local character has their own library. The guide advances to attribute points after a template is saved and you choose **Continue**.

## Storage and reproduction

Stop the game before backing up the entire save directory. A saved library uses a `PR16` prefix. Older executables cannot read that prefix. Each local campaign has a 64 KiB limit and each form a 4 KiB body limit. The editor accepts up to 40 characters in a name. The local server trims it and checks up to 64 UTF-16 code units.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/500648ae60747821cbdfabacea2064a3992d97af), run both offline commands with Python 3.11 or later. Omit `--verify-sources` on later checkouts, including the [two presentation edits](results/REPORT.md#final-page-changes) made after measurement.

```sh
python3 -B realm/rotations/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/rotations/results
```

For a fresh run use the [Linux setup](../../README.md#reproduce-from-source) and run from the repository root.

```sh
node realm/checks/rotations.mjs
node realm/checks/choice_replay.mjs --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/rotations/results/check.py --timings ordered/realm/rotations
```
