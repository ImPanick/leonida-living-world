# Feature support

The native add-on and offline CLI are separate entry points. The
[adapter contract](native-adapter.md) gives exact SDK and runtime limitations.

| Feature | Native add-on | Offline rules |
| --- | --- | --- |
| Greetings | Timed facing + authored subtitle requests; five-second actor cooldown | Varied greetings, refusal, directions and harmless repetition cases |
| NPC social pairs | Rare bounded facing/subtitle requests between idle NPCs | Greetings, arguments, gatherings, help, lost property |
| District variety | No verified map/district integration | Four original profiles, supplied revisions, regional preferences/home districts |
| Ambient frequency | Off/Rare/Occasional menu control | Rare base rates, density/time/weather, global/area/crime cooldowns, window and concurrency budget |
| Sidewalk/traffic | No navigation executor | Space requests, wait/detour, fair collision responsibility, yield/breakdown/courtesy |
| Crime | Disabled | Abstract NPC deals, theft, muggings, robberies, residential/commercial burglary and breaking-and-entering |
| Agency | Manual greeting or ambient NPC scenes | Ignore, help, secondary robbery/restitution, optional synthetic interception; no forced combat |
| Witness/police | No verified crime/offender integration | Consistent sight/hearing attribution, delayed calls and existing local officer investigation proposals |
| Pursuit/arrest | Disabled | No invented native pursuit/arrest outcome |
| Stash | Native transfers refused | Conserved atomic existing-bag SQLite consequences, recovery and durable idempotency |
| Burglary loot | Native awards refused | Isolated finite encounter props, once-only synthetic receipts, cleanup; no saved/player/mission loot debit |
| Protection | Documented context/entity gates, revalidation, bounded timed requests | Session/slot/generation/profile/quest safeguards and cancellation |

No game runtime, task completion, quest/save integrity or native frame cost was
verified here. Default-disabled native modules require explicit per-load enabling.
All CLI features default off. Extended setup and controls are in
[installation](installation.md), [user guide](user-guide.md) and
[ambient world](ambient-world.md).
