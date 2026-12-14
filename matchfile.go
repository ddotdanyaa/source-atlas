// Evaluate file selection only. Input stays in memory. No compilation of samples.
package main

import (
	"bytes"
	"encoding/json"
	"go/build"
	"io"
	"os"
	"runtime"
	"strings"
)

type sample struct {
	Name string
	Data []byte
}
type answer struct {
	Matches map[string]bool
	Errors  map[string]string
	Version string
}

func main() {
	dec := json.NewDecoder(os.Stdin)
	enc := json.NewEncoder(os.Stdout)
	for {
		var row sample
		if err := dec.Decode(&row); err == io.EOF {
			return
		} else if err != nil {
			panic(err)
		}
		if strings.ContainsAny(row.Name, "/\\") || !strings.HasSuffix(row.Name, "_test.go") {
			panic("invalid sample")
		}
		result := answer{map[string]bool{}, map[string]string{}, runtime.Version()}
		for _, platform := range []string{"linux", "plan9", "windows", "darwin"} {
			c := build.Default
			c.GOOS = platform
			c.GOARCH = "amd64"
			c.CgoEnabled = false
			c.UseAllFiles = false
			c.BuildTags = nil
			c.OpenFile = func(_ string) (io.ReadCloser, error) { return io.NopCloser(bytes.NewReader(row.Data)), nil }
			ok, err := c.MatchFile(".", row.Name)
			if err != nil {
				result.Errors[platform] = "match_error"
			} else {
				result.Matches[platform] = ok
			}
		}
		if err := enc.Encode(result); err != nil {
			panic(err)
		}
	}
}
