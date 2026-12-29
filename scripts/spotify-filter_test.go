package main

import "testing"

func TestVersions(t *testing.T) {
	explicit := true
	for _, tc := range []struct {
		q string
		n int
	}{
		{"north wind", 1}, {"north wind remix", 2},
	} {
		data := map[string]*section{"tracks": {Items: []item{
			{Name: "North Wind - Original Motion Picture Soundtrack", Explicit: &explicit},
			{Name: "North Wind remix"}, {Name: "North Wind hardstyle"},
		}}}
		filter(data, tc.q)
		got := data["tracks"].Items
		if len(got) != tc.n || got[0].Name != "North Wind" || got[0].Explicit != &explicit {
			t.Fatal(got)
		}
	}
}
