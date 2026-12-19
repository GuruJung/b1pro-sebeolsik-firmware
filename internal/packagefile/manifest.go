package packagefile

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"regexp"
	"strings"
	"time"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/b1fw/profiles"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
)

const timestamp = "2006-01-02T15:04:05Z"

var (
	boardID = regexp.MustCompile("^[ -~]{1,128}$")
	version = regexp.MustCompile("^[A-Za-z0-9.+_-]{1,48}$")
	commit  = regexp.MustCompile("^[a-f0-9]{40}$")
)

// Read only the variant and origin metadata; regenerate every other field from trusted
// constants and validated blocks. Byte equality rejects missing/extra fields,
// duplicate keys, noncanonical JSON, and booleans masquerading as integers.
func parseManifest(raw, image []byte) (*Package, error) {
	var meta struct {
		Kind     string `json:"package_type"`
		Firmware struct {
			Variant string `json:"variant"`
		} `json:"firmware"`
		Backup struct {
			BoardID   string `json:"board_id"`
			CreatedAt string `json:"created_at"`
		} `json:"backup"`
		Build struct {
			Commit    string  `json:"source_commit"`
			CreatedAt string  `json:"created_at"`
			Version   *string `json:"version"`
		} `json:"build"`
	}
	if json.Unmarshal(raw, &meta) != nil {
		return nil, invalid
	}
	p := &Package{Kind: meta.Kind, Variant: meta.Firmware.Variant, Image: image}
	if p.Kind == Backup {
		p.BoardID, p.CreatedAt = meta.Backup.BoardID, meta.Backup.CreatedAt
	} else {
		p.Commit, p.CreatedAt = meta.Build.Commit, meta.Build.CreatedAt
		if meta.Build.Version != nil {
			p.Version = *meta.Build.Version
		}
	}
	if err := firmware.Validate(image, p.Kind == Backup); err != nil {
		return nil, err
	}
	expected, err := p.manifest()
	if err != nil || !bytes.Equal(raw, expected) {
		return nil, invalid
	}
	return p, nil
}

func (p *Package) manifest() ([]byte, error) {
	date, err := time.Parse(timestamp, p.CreatedAt)
	if err != nil || date.Year() == 0 || date.Format(timestamp) != p.CreatedAt {
		return nil, invalid
	}
	var device map[string]string
	if err := json.Unmarshal(profiles.Device, &device); err != nil {
		return nil, invalid
	}
	blocks := len(p.Image) / firmware.Block
	m := map[string]any{
		"schema_version": 1, "package_type": p.Kind, "device": device,
		"memory": map[string]any{
			"start_address":         fmt.Sprintf("0x%08X", firmware.Start),
			"end_address_exclusive": fmt.Sprintf("0x%08X", firmware.Start+blocks*firmware.Payload),
			"payload_size":          firmware.Payload, "block_count": blocks,
		},
		"integrity": map[string]any{
			"algorithm": "SHA-256", "file_size": len(p.Image), "sha256": fmt.Sprintf("%x", sha256.Sum256(p.Image)),
		},
	}
	var v *string
	var name string
	switch p.Kind {
	case Backup:
		if p.Variant != SnapshotVariant || !boardID.MatchString(p.BoardID) || strings.TrimSpace(p.BoardID) == "" {
			return nil, invalid
		}
		name = "B1 Pro Backup"
		m["backup"] = map[string]string{"board_id": p.BoardID, "created_at": p.CreatedAt, "source": "CURRENT.UF2"}
	case Release, Development:
		if (p.Variant != Classic && p.Variant != Standalone) || !commit.MatchString(p.Commit) {
			return nil, invalid
		}
		if p.Version != "" {
			if !version.MatchString(p.Version) {
				return nil, invalid
			}
			v = &p.Version
		}
		name = "B1 Pro Sebeolsik 390"
		m["build"] = map[string]any{"source_commit": p.Commit, "created_at": p.CreatedAt, "version": v}
	default:
		return nil, invalid
	}
	m["firmware"] = map[string]any{
		"name": name, "version": v, "variant": p.Variant, "format": "UF2",
		"family_id": fmt.Sprintf("0x%08X", firmware.Family),
	}
	var raw bytes.Buffer
	enc := json.NewEncoder(&raw)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(m); err != nil {
		return nil, err
	}
	return bytes.TrimSuffix(raw.Bytes(), []byte{'\n'}), nil
}
