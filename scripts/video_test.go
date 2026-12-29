package main

import "testing"

func TestRank(t *testing.T) {
	q := norm("Север — Луна")
	for _, title := range []string{"Север Луна (slowed + reverb)", "Север Луна фонк", "Север Луна sped up", "Север Луна караоке", "Чужой трек"} {
		if score(q, title, "Север") != 0 {
			t.Fatal(title)
		}
	}
	if score(q, "Луна", "Север") <= score(q, "Север Луна (lyrics)", "Channel") {
		t.Fatal("wrong artist priority")
	}
}
