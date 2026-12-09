import TorontoLaw.CompiledLaw

namespace TorontoLaw.CompiledLaw.Tests

def fixture : Shard :=
  ⟨⟨7, "https://example.com/bylaw", "test-not-a-source-digest", 2, "", #[]⟩,
   #[
      ⟨1, #[⟨1, .sectionHeading, some ⟨"7-5", #[#["article:II"]], #["fixture"], 1, 1⟩,
                #[], #["Heading"], #[]⟩,
              ⟨2, .clause, some ⟨"7-5", #[#["article:II"]], #["fixture"], 1, 1⟩,
                #["A.", "(1)"], #["Exact  spaces"], #[]⟩]⟩,
      ⟨2, #[⟨1, .continuation, some ⟨"7-5", #[#["article:II"]], #["fixture"], 1, 1⟩,
                #["A.", "(1)"], #["continues"], #[]⟩,
              ⟨2, .editorial, none, #[], #["not assigned"], #[]⟩]⟩
   ]⟩

theorem exactLayout :
    fixture.layout = "Heading\nExact  spaces\x0ccontinues\nnot assigned\x0c" := by decide

theorem exactQueryAcrossPhysicalPages :
    (fixture.query "7-5").toList.map (fun (n,b) => (n, b.role, b.clausePath.toList)) =
      [(1, .sectionHeading, []), (1, .clause, ["A.", "(1)"]),
        (2, .continuation, ["A.", "(1)"])] := by decide

theorem unrelatedIDAbsent : (fixture.query "7-50").isEmpty = true := by decide

#print axioms exactLayout
#print axioms exactQueryAcrossPhysicalPages
#print axioms unrelatedIDAbsent

end TorontoLaw.CompiledLaw.Tests
