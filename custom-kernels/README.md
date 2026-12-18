# Custom SPICE kernels

Use one workspace per planetary system. Start with the system README and add directories as they acquire content. The [TRAPPIST-1 workspace](trappist-1/README.md) records the initial sources and the handoff to scene and appearance authors. The [Kepler-47 workspace](kepler-47/README.md) follows a binary system from its published state vectors through validation and SPICE readback.

| Path within a system workspace | Contents                                                                                                                                                               |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `research/sources.md`          | Citations, source versions, retrieval details, and redistribution terms.                                                                                               |
| `research/raw/`                | Original source tables and research exports in their native formats.                                                                                                   |
| `research/analysis/`           | Written analyses, notebooks, and comparisons that explain the modeling choices.                                                                                        |
| `research/results/`            | Derived research outputs worth preserving, such as residual tables or comparisons of candidate solutions.                                                              |
| `model/`                       | Exact machine-readable inputs and adopted assumptions, linked to their supporting research. Record epochs, units, and frame conventions with the values they describe. |
| `build/`                       | System-specific generator code, pinned dependencies, and regeneration instructions.                                                                                    |
| `validation/`                  | Reference data, checks, and retained results for the published kernel pack.                                                                                            |
| `release.md`                   | Published paths and checksums, model revision, required dependencies and load order, supported coverage, and links to the validation results.                          |

## Storage and release

Commit approved kernels and durable, redistributable research inputs and results to regular Git. Keep reproducible temporary output and exploratory kernel builds in an ignored working directory. If a dataset is too large for Git or its terms prevent redistribution, record its exact version, where to retrieve it, and a checksum when available.

Once a pack is approved, commit its runtime files under `public/static/kernels/<system>/` alongside its release record. Reference shared files in [the NAIF asset directory](../public/static/kernels/naif/) at their existing paths. The [scene definition](../docs/scene-authoring.md) selects the ordered pack and the playback interval exposed by the viewer. Check each shipped file against the deployment target's size limits.

Regenerate kernels through a separate, documented workflow using pinned inputs. Normal CI exercises the checked-in pack through the viewer's SPICE path once the scene uses it. Check required position and frame queries at both advertised playback boundaries and representative times within the interval.
