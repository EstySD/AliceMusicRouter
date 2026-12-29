// Reduce catalog metadata before BusyBox awk scoring, preserving availability and explicit flags.
package main

import (
	"encoding/json"
	"os"
	"regexp"
	"strings"
	"unicode"
)

type item struct {
	Name     string `json:"name"`
	URI      string `json:"uri"`
	Artists  []item `json:"artists,omitempty"`
	Playable *bool  `json:"is_playable,omitempty"`
	Local    *bool  `json:"is_local,omitempty"`
	Explicit *bool  `json:"explicit,omitempty"`
	Public   *bool  `json:"public,omitempty"`
}
type section struct {
	Items []item `json:"items"`
}

var variants = regexp.MustCompile(`\b(hardtekk|hardstyle|phonk|remix|mashup|slowed|reverb|sped up|speed up|cover|karaoke|nightcore|bass boosted)\b|(?:^| )(фонк|кавер|ремикс|ускоренная|замедленная|караоке|хардстайл|хардтек)(?: |$)`)
var suffix = regexp.MustCompile(`(?i)\s*[-–—(\[]\s*(original motion picture soundtrack|original soundtrack|original mix|radio edit|official audio|single version|remastered(?: [0-9]{4})?)[)\]]?\s*$`)

func clean(s string) string {
	return strings.Join(strings.FieldsFunc(strings.ToLower(s), func(r rune) bool { return !unicode.IsLetter(r) && !unicode.IsDigit(r) }), " ")
}
func filter(data map[string]*section, q string) {
	q = clean(q)
	for category, group := range data {
		if group == nil || category != "tracks" && category != "albums" {
			continue
		}
		out := group.Items[:0]
		for _, v := range group.Items {
			title := clean(v.Name)
			tags := variants.FindAllString(title, -1)
			requested := false
			for _, tag := range tags {
				if strings.Contains(" "+q+" ", " "+strings.TrimSpace(tag)+" ") {
					requested = true
					break
				}
			}
			if len(tags) > 0 && !requested {
				continue
			}
			if category == "tracks" && clean(v.Name) != q {
				if base := suffix.ReplaceAllString(v.Name, ""); base != "" {
					v.Name = base
				}
			}
			out = append(out, v)
		}
		group.Items = out
	}
}
func main() {
	var data map[string]*section
	if len(os.Args) != 2 || json.NewDecoder(os.Stdin).Decode(&data) != nil || data == nil {
		os.Exit(1)
	}
	filter(data, os.Args[1])
	if json.NewEncoder(os.Stdout).Encode(data) != nil {
		os.Exit(1)
	}
}
