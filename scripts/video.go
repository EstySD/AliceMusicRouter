// Metadata only. The station's curl handles TLS and the existing proxy.
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"regexp"
	"strings"
	"time"
	"unicode"
)

var validID = regexp.MustCompile("^[a-zA-Z0-9_-]{11}$")
var version = regexp.MustCompile(`(^| )(remix|mix|phonk|slowed|speed up|sped up|reverb|cover|mashup|live|nightcore|фонк|кавер|ремикс|ускоренная|замедленная|пародия)( |$)`)

func norm(s string) string {
	words := strings.FieldsFunc(strings.ToLower(strings.ReplaceAll(s, "ё", "е")), func(r rune) bool { return !unicode.IsLetter(r) && !unicode.IsDigit(r) })
	for i, w := range words {
		if w == "фейс" {
			words[i] = "face"
		}
	}
	return strings.Join(words, " ")
}
func score(q, title, owner string) int {
	t, a := norm(title), norm(owner)
	if q == "" || t == "" || version.MatchString(t) && !version.MatchString(q) {
		return 0
	}
	bonus := 0
	for _, suffix := range []string{"official music video", "official video", "официальный клип", "official audio", "original motion picture soundtrack", "оригинальный клип", "original video", "music video", "клип", "audio", "lyrics", "текст песни", "текст и песня", "текст"} {
		if strings.HasSuffix(t, " "+suffix) && t != q {
			t = strings.TrimSuffix(t, " "+suffix)
			if strings.HasPrefix(suffix, "official") || suffix == "официальный клип" {
				bonus = 2
			} else if strings.HasPrefix(suffix, "original") || suffix == "оригинальный клип" {
				bonus = 1
			} else {
				bonus = -1
			}
			break
		}
	}
	if q == a+" "+t || q == t+" "+a {
		return 10 + bonus
	}
	if q == t {
		if a != "" && strings.HasPrefix(t, a+" ") {
			return 9 + bonus
		}
		return 5 + bonus
	}
	return 0
}

type label struct {
	SimpleText string
	Runs       []struct{ Text string }
}

func (l label) text() string {
	s := l.SimpleText
	for _, r := range l.Runs {
		s += r.Text
	}
	return s
}

type video struct {
	VideoID                      string
	Title, OwnerText, LengthText label
}

func selectVideo(input io.Reader, q string, debug bool) string {
	var page struct {
		Contents struct {
			TwoColumnSearchResultsRenderer struct {
				PrimaryContents struct {
					SectionListRenderer struct {
						Contents []struct {
							ItemSectionRenderer struct {
								Contents []struct{ VideoRenderer *video }
							}
						}
					}
				}
			}
		}
	}
	if json.NewDecoder(io.LimitReader(input, 4<<20)).Decode(&page) != nil {
		return ""
	}
	best, id := 0, ""
	for _, section := range page.Contents.TwoColumnSearchResultsRenderer.PrimaryContents.SectionListRenderer.Contents {
		for _, item := range section.ItemSectionRenderer.Contents {
			v := item.VideoRenderer
			if v == nil || !validID.MatchString(v.VideoID) || v.LengthText.text() == "" {
				continue
			}
			rank := score(q, v.Title.text(), v.OwnerText.text())
			if debug {
				fmt.Fprintf(os.Stderr, "%d %q\n", rank, v.Title.text())
			}
			if rank > best {
				best, id = rank, v.VideoID
			}
		}
	}
	return id
}
func main() {
	if len(os.Args) != 3 {
		return
	}
	q := norm(os.Args[2])
	if q == "" {
		return
	}
	if os.Args[1] == "request" {
		json.NewEncoder(os.Stdout).Encode(map[string]any{"query": q, "params": "EgIQAQ%3D%3D", "context": map[string]any{"client": map[string]string{"clientName": "WEB", "clientVersion": "2." + time.Now().UTC().Format("20060102") + ".01.00", "hl": "ru", "gl": "US"}}})
		return
	}
	fmt.Print(selectVideo(os.Stdin, q, os.Args[1] == "debug"))
}
