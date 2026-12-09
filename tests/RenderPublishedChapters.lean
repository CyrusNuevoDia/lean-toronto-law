import TorontoCompiled

-- Internal verifier input: Python consumes and hashes the output, not the logs.
def main : IO Unit := do
  for shard in TorontoCompiled.shards do
    shard.writeLayout
