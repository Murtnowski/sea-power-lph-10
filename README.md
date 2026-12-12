# USS Tripoli (LPH-10) for Sea Power

USS Tripoli is a standalone U.S. Navy vessel based on the Iwo Jima-class helicopter assault ship, with dated early-1970s weapon fits in one ship entry. The original ship model features two forward bridge window rows, a rounded flight-deck prow over a raked hull stem, and two moving aircraft elevators. The embarked air group contains twelve CH-46 Sea Knights from HMM-165, using Sea Power's existing helicopters.

## Install on Steam

[Subscribe to USS Tripoli on Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3855041745) to install the mod through Steam.

For a manual installation from this repository:

1. In Steam, right-click Sea Power and choose **Manage → Browse local files**.
2. Copy the entire `USS Tripoli LPH-10` folder into `Sea Power_Data\StreamingAssets`. The mod's `_info.ini` should be directly inside `StreamingAssets\USS Tripoli LPH-10`.
3. Launch Sea Power and check **Mod Manager**. Enable **USS Tripoli (LPH-10)** if its checkbox is clear.
4. Open **Scenarios → USS Tripoli (LPH-10) → Helicopter Deck Trials (1972)**. Select Tripoli and queue the four prepared Sea Knights in **Flight Deck**. Watch both elevators, then order the airborne flight to **Return to Base** together. After this baseline test, prepare additional helicopters to try five-to-eight-aircraft groups. To use Tripoli in another scenario, add her to a U.S. vessel group on the player side in the Mission Editor.

The mod targets Sea Power 0.9.3 (build 261116) and uses the game's native OBJ loader and stock gun, launcher, and director assets. It needs no Workshop dependencies.

## Dated weapon fits

Tripoli remains a single vessel entry. The native loadout names are `Default` and `Late`:

| Fit | Mission Editor selection year | Visible and functional armament |
| --- | --- | --- |
| Default | 1966–1972 | Four twin 3-inch/50 gun mounts: two in tandem on the starboard side ahead of the island, plus one at each stern corner. |
| Late | 1973 onward | Two twin 3-inch/50 mounts and two eight-cell Mk25 Sea Sparrow launchers, with two Mk115 directors. The forwardmost starboard mount and port stern mount become launchers. |

The 1973 cutoff is a provisional year-level representation of the refit visible in the July 1973 photograph; the exact installation month is not established. Selecting a fit changes weapon systems, sensors, and visible mount parts together. The hull, elevators, flight-deck routes, air group, and buoyancy setup are shared by both fits.

Start a fresh **Helicopter Deck Trials (1972)** scenario to check the four-gun fit, or **Helicopter Deck Trials (1973)** for the mixed gun/Sea Sparrow fit. These scenarios explicitly select `Default` and `Late`, respectively. In the Mission Editor, set the mission year before selecting Tripoli's grouped vessel entry: the native picker chooses the newest eligible dated fit. Its dated children also allow an explicit fit choice. The editor saves that choice in the scenario. Changing an existing scenario's date alone does not refit ships already placed; reselect the appropriate fit. There is no `DateBased` runtime loadout name and no automatic mid-scenario refit.

Mounts use stock Sea Power assets and weapon definitions. Gun ammunition uses the stock Austin baseline of 600 rounds per twin mount; each launcher has eight ready missiles and no assumed spare missile inventory. Early gun fire control uses the stock Austin optical approximation. Small director platforms, their exact positions, and the choice of which tandem forward gun was replaced are reconstructed from photographs rather than confirmed installation drawings. These are documented game approximations. No Phalanx, Mk29 launcher, or ESSM is included in these 1970s fits.

## Scope of this build

The model depicts early-1970s configurations. The air group represents the HMM-165 Sea Knights aboard in 1972 and is shared by both trial scenarios. The mixed historical deployment also included CH-53 Sea Stallions and UH-1Es. This experimental flight-deck configuration makes all eight painted helicopter spots available for both takeoff and recovery. Launch and recovery point IDs match the painted spot numbers. The port elevator E1 serves spots 1–4; the aft starboard elevator E2 serves spots 5–8.

The full hull has separate normal and coarse kinematic collider instances. The normal instance supplies full-depth bounds to the game's buoyancy calculation; the coarse instance retains the existing collision switching. Previously, the only normal mesh collider was the 0.37 m thick flight-deck slab. The engine derives its buoyancy height from half the normal collider bounds' vertical thickness, so that setup created a 0.185 m response height rather than the full hull's 11.05 m. Adding the normal hull collider corrects this bounds error and targets the reported rapid side-to-side rocking. The collider configuration and mesh bounds have been checked; the effect on live roll still needs a same-condition flight-trials test at normal speed.

Each spot has an outbound elevator-to-launch path and an inbound recovery-to-elevator path. The routes follow the preview's forward and aft taxi spines. Complete taxi paths give the engine the correct backwards-taxi flag for aft-bound movements; helicopter staging and landing headings remain toward the bow. E1 prefers launch spots 1, 2, 3, 4 in that order. E2 prefers 7, 8, 6, 5, subject to availability, so the farthest aft branches can fill before nearer ones. Eight parking slots allow preparation requests larger than four helicopters; the four ground crew and twelve-aircraft air group are retained.

Same-spot takeoff and recovery reservations exclude one another. Recoveries also reserve their bank's shared taxi lane and elevator, allowing one recovery stream per bank rather than eight independent streams. Each recovery point retains its 65-second assignment interval. Recovery spot 4 reserves both banks because of the nearby E2 transit; launch spot 4 blocks E2 launches. Stern launch spots 6/8 and 7/8 mutually exclude one another because their estimated CH-46 turning-rotor envelopes overlap. The recovery bank exclusions cover those stern conflicts during recovery and mixed operations.

Returning helicopters use a compact, helicopter-specific holding circuit off the starboard quarter. Its four ship-relative waypoints lie about 0.32–0.81 nautical miles (0.59–1.51 km) from the ship, with a base altitude of 400 ft and the existing 200 ft vertical stack spacing. Hold entry is set to 1.2 nautical miles. Previously the helicopters fell back to the generic carrier hold, about 2.5 nautical miles across with an 800 ft base altitude and a 3 nautical mile entry threshold. These distances describe waypoint locations; actual turns may extend beyond them. The eight recovery approaches, deck routes, and traffic exclusions retain their previous settings. This is an experimental game configuration and still needs an in-game return-to-base check.

The game chooses recovery points in configuration order, so the eight definitions do not guarantee that every spot will be used during one flight. Earlier points may be selected repeatedly once their intervals expire. This build has passed configuration, path-reference, and blocking checks; actual simultaneous operations, taxi clearances around staged aircraft, and backwards-taxi headings still need a live flight test. Start a fresh scenario after restarting the game. Launch the prepared four-aircraft group, return it together, and watch for recovery assignments in both banks. Then try larger groups and repeated cycles. Note the painted spot number, elevator, and phase if a helicopter stalls, turns unexpectedly, or clips another model.

The island follows Baker's 1972 profile and the July 1973 Subic Bay photograph. It has two forward bridge levels with separately modeled glazing, a braced pole mast, and a projecting aft flight-control cabin beside the rounded radar enclosure. Two recessed galleries with solid bulwarks face the flight deck. The lower gallery's access stair is fitted fore-and-aft beneath its edge, and open rails surround the exposed bridge roof and equipment landings. Pane spacing, exact railing breaks, and the direction of the partly obscured stair are estimates from the available views.

Both elevator platforms measure 50 × 34 ft (15.24 × 10.36 m), with open safety nets outside the solid plate. The CH-46 turns to face the bow before either lift moves. Its ride position centers the airframe on the platform for both launch and recovery.

The deck paint combines Tripoli's eight-spot helicopter layout with the solid yellow tramway visible in the later photographs. The port-side stripe runs inside the row of five port spots. Spot 8 sits aft of spot 7 on the starboard side of the stripe. The exact stencil positions are estimates from the photographs and the typical LPH diagram. The July 1972 color photo guides the white deck dashes and double yellow elevator borders.

The stern follows the July 1973 port-quarter photograph and the 1972 profile drawing. The broad flight deck overhangs a raked transom that narrows toward the waterline. Two rounded corner platforms flank a railed service gallery. Below it, recessed mooring openings, a center fairlead, and small dark `TRIPOLI` lettering give the stern its profile. The dimensions and details inside the recesses are estimates from the photographs and drawing.

The animated propeller has a diameter of about 6.8 m based on the scale of Tripoli's 1972 profile. It uses four bronze blades based on documentation for her sister ship USS New Orleans (LPH-11). Blade pitch, sweep, and hub contours are visual estimates.

All ten deck-edge whip antennas are shown lowered outboard for flight operations. Six are on port and four are on starboard. The count and placement are a reconstruction from the photographs and profile.

An open lattice arm projects from the port catwalk aft of the elevator. Its gallery and position follow the 1972 plan, and the diagonal bracing and upright end frame follow period photographs. The lattice is part of the visual model.

To rebuild the model and its texture, run `python source/build_model.py` from the mod folder. The generator uses the Python standard library.

## Development credit

I used OpenAI Codex to help write the scripts that generate Tripoli’s model and deck texture, configure the ship, and create the trial scenarios. I guided the reconstruction using historical photographs and tested helicopter operations in Sea Power.

## License

The [MIT License](LICENSE) covers the contributors' original work in this mod, including the ship model, texture, source code, configuration, scenarios, and documentation. You may adapt and redistribute those materials, including through Steam Workshop, with the license notice. Stock assets loaded from Sea Power and external reference materials remain subject to their respective owners' terms.

## References

- [Naval History and Heritage Command's USS Tripoli history and photographs](https://www.history.navy.mil/browse-by-topic/ships/modern-ships/uss-tripoli.html)
- [U.S. Navy photograph NH 107676, Tripoli entering Subic Bay in July 1973](https://www.history.navy.mil/our-collections/photography/numerical-list-of-images/nhhc-series/nh-series/NH-107000/NH-107676.html)
- [A. D. Baker III's drawing of Tripoli's 1972 configuration](https://www.navsource.net/archives/10/11/10111086.jpg)
- [Marine Corps AV-8A Concept of Operations Study, Annex C, LPH elevator dimensions](https://upload.wikimedia.org/wikipedia/commons/d/df/AV-8A_concept_of_operations_study_%28IA_av8aconceptofope00gris%29.pdf)
- [U.S. Navy overhead photograph from Tripoli's 1967 cruise book](https://commons.wikimedia.org/wiki/File:Aerial_view_of_USS_Tripoli_(LPH-10)_underway,_in_1967.jpg)
- [Murrie Hubbard's July 1972 flight-deck photograph](https://navsource.net/archives/10/11/101110109.jpg)
- [Mark Heilenday's March 1981 aerial photograph](https://navsource.net/archives/10/11/101110141.jpg)
- [U.S. Army FM 1-564, Figure 4-2, typical LPH helicopter spotting plan](https://www.bits.de/NRANEU/others/amd-us-archive/fm1-564%2897%29.pdf#page=41)
- [U.S. Navy aerial photograph DN-SC-93-04557, solid yellow tramway](https://www.history.navy.mil/content/history/nhhc/our-collections/photography/numerical-list-of-images/nara-series/dn-series/dn-sc-93-04557-uss-tripoli--lph-10-.html)
- [U.S. Navy flight-deck photograph by PH2 Michael Flynn, May 1987](https://navsource.net/archives/10/11/101110128.jpg)
- [Naval Sea Systems Command's USS Tripoli historical evaluation](https://www.navsea.navy.mil/Portals/103/Documents/TeamShips/SEA21/InactiveShips/Historic/2015/TRIPOLI%20%28LPH%2010%29%20Final%20DOI.pdf)
- [U.S. Navy FACEPLATE, Summer 1976, USS New Orleans propeller repair](https://www.navsea.navy.mil/Portals/103/Documents/SUPSALV/faceplate/1976_Summer.pdf#page=28)
- [Naval Accidents 1945–1988, USS New Orleans entry, p. 52](https://uploads.fas.org/2014/05/NavalAccidents1945-1988.pdf)
- [National Archives, Marine Aircraft Group 36 command chronology](https://nara-media-001.s3.amazonaws.com/arcmedia/usmc/083/00005962.pdf)
- [Sea Power manual, Mod Manager and Mission Editor](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/1286220/manuals/9d1acaf69b93dc4b95044ce5894476713ea1bb0e/SeaPower_Manual_en003.pdf?t=1754660482)
