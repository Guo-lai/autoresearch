# M13 recovery entrypoint

Check the existing controller first; never start a duplicate.
Use recovery_control.py with explicit --work-root and --rep-root.
Persisted FunctionCall IDs and attempt records are in progress.json.
The two older entrypoints reject this recovery ledger to prevent repeated
developers or accidental over-budget attempts. Do not bypass those guards.

The fixed replication/launcher/manifest/registration bytes remain unchanged.
The frozen child forbids network. The parent must allow Modal result transport;
do not add block_network=True to its wrapper. Result bundles persist on Volume.
Rescued outputs may lack command rc, exact time and peak memory; leave unknowns
blank. Observer resource fields are not valid analysis resource measurements.
Never infer an extra spare attempt from an unreturned old call's metadata.

orchestrate_finish.py waits until all actual analysis calls are terminal before
stopping its own idle cloud app and reconnecting the corrected controller.
finalize_m13.py supports explicit output gaps, original billing encodings,
opaque hashes, environment, Volume deletion evidence, inventory and receipt.
