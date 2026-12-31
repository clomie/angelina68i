// route は、2 層基板の配線を格子の上で求める。
//
// ネットを 1 本ずつ最短経路で引き、重なった場所の費用を上げながら全体を引き直す (PathFinder 法)。
// 重なりが無くなったら、線とビアを JSON で書き出す。
package main

import (
	"container/heap"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"math/rand/v2"
	"os"
	"slices"
	"sort"
)

const (
	grid      = 0.25
	halfTrack = 0.125
	halfVia   = 0.3
	clearance = 0.2
	edgeGap   = 0.4
	holeGap   = 0.25
	screwR    = 2.6
	eps       = 1e-6
	viaCost   = 14.0
	turnCost  = 0.6
	// shortYield は、short のネットが重なりを避ける強さである。1 だとほかのネットと同じになる。
	shortYield = 0.2
	dropReach  = 1.5
)

type point [2]float64

type pad struct {
	Ref     string  `json:"ref"`
	Num     string  `json:"num"`
	Net     string  `json:"net"`
	Layers  []int   `json:"layers"`
	Poly    []point `json:"poly"`
	Through bool    `json:"through"`
}

type input struct {
	Outline []point `json:"outline"`
	Pads    []pad   `json:"pads"`
	Holes   []struct {
		X, Y, D float64
		Screw   bool
	} `json:"holes"`
	Keepouts []struct {
		Poly   []point `json:"poly"`
		Layers []int   `json:"layers"`
	} `json:"keepouts"`
	NoVia [][]point `json:"noVia"`
	// Metal は、配線が近づけない金属である。端子ではないため、ここへは線をつながない。
	Metal []pad `json:"metal"`
	// Chains は、線を通す端子の順番である。ネット名ごとに、端子を「部品.番号」で並べる。
	Chains map[string][]string `json:"chains"`
	// Short は、遠回りさせたくないネットの名前である。重なったときに、ほかのネットのほうが場所を譲る。
	Short []string `json:"short"`
	// Drops は、反対の面のベタへ下りるビアをすぐ横に置く端子である。「部品.番号」で書く。
	Drops []string `json:"drops"`
	// Seed は、引く順番を決める最初の番号である。
	Seed int `json:"seed"`
}

type segment struct {
	Net   string `json:"net"`
	Layer int    `json:"layer"`
	A     point  `json:"a"`
	B     point  `json:"b"`
}

type via struct {
	Net string `json:"net"`
	At  point  `json:"at"`
}

type output struct {
	Segments []segment `json:"segments"`
	Vias     []via     `json:"vias"`
}

func inside(p point, poly []point) bool {
	in := false
	for i, j := 0, len(poly)-1; i < len(poly); j, i = i, i+1 {
		a, b := poly[i], poly[j]
		if (a[1] > p[1]) != (b[1] > p[1]) && p[0] < (b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0] {
			in = !in
		}
	}
	return in
}

func edgeDistance(p point, poly []point) float64 {
	best := math.Inf(1)
	for i, j := 0, len(poly)-1; i < len(poly); j, i = i, i+1 {
		a, b := poly[j], poly[i]
		dx, dy := b[0]-a[0], b[1]-a[1]
		t := 0.0
		if l := dx*dx + dy*dy; l > 0 {
			t = math.Max(0, math.Min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l))
		}
		best = math.Min(best, math.Hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy))
	}
	return best
}

func distance(p point, poly []point) float64 {
	if inside(p, poly) {
		return 0
	}
	return edgeDistance(p, poly)
}

func pointToSegment(p, a, b point) float64 {
	dx, dy := b[0]-a[0], b[1]-a[1]
	t := 0.0
	if l := dx*dx + dy*dy; l > 0 {
		t = math.Max(0, math.Min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l))
	}
	return math.Hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)
}

func side(p, a, b point) bool {
	return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]) > 0
}

// segmentDistance は、線分 ab と多角形の辺の最短距離を返す。
func segmentDistance(a, b point, poly []point) float64 {
	best := math.Inf(1)
	for i, j := 0, len(poly)-1; i < len(poly); j, i = i, i+1 {
		c, d := poly[j], poly[i]
		if side(a, c, d) != side(b, c, d) && side(c, a, b) != side(d, a, b) {
			return 0
		}
		best = min(best, pointToSegment(a, c, d), pointToSegment(b, c, d), pointToSegment(c, a, b), pointToSegment(d, a, b))
	}
	return best
}

type router struct {
	x0, y0 float64
	w, h   int
	// 固定の障害物。0 は空き、正の値はそのネットだけが通れる、-1 はどのネットも通れない。
	fixedTrack [2][]int32
	fixedVia   []int32
	// 格子点から 4 方向 (右、右下、下、左下) へ 1 歩進む線の障害物。
	// 両端の点が障害物から離れていても、途中が角に近づくことがある。
	fixedStep [2][4][]int32
	// 他のネットの線とビアが通行を妨げている数。
	usedTrack [2][]int16
	usedVia   []int16
	histTrack [2][]float32
	histVia   []float32
	names     []string
	pads      map[int][]pad
	chains    map[string][]string
	short     []string
	drops     []string
}

func (r *router) at(i int) point {
	return point{r.x0 + float64(i%r.w)*grid, r.y0 + float64(i/r.w)*grid}
}

func (r *router) around(poly []point, margin float64, f func(i int, p point)) {
	x0, y0, x1, y1 := math.Inf(1), math.Inf(1), math.Inf(-1), math.Inf(-1)
	for _, p := range poly {
		x0, y0 = math.Min(x0, p[0]), math.Min(y0, p[1])
		x1, y1 = math.Max(x1, p[0]), math.Max(y1, p[1])
	}
	for y := max(0, int((y0-margin-r.y0)/grid)); y <= min(r.h-1, int((y1+margin-r.y0)/grid)+1); y++ {
		for x := max(0, int((x0-margin-r.x0)/grid)); x <= min(r.w-1, int((x1+margin-r.x0)/grid)+1); x++ {
			i := y*r.w + x
			f(i, r.at(i))
		}
	}
}

func claim(cell *int32, net int32) {
	if *cell == 0 {
		*cell = net
	} else if *cell != net {
		*cell = -1
	}
}

// ahead は、方向 k へ 1 歩進んだ点を返す。
func (r *router) ahead(p point, k int) point {
	return point{p[0] + float64(steps[k][0])*grid, p[1] + float64(steps[k][1])*grid}
}

func newRouter(in input) *router {
	in0 := in
	x0, y0, x1, y1 := math.Inf(1), math.Inf(1), math.Inf(-1), math.Inf(-1)
	for _, p := range in.Outline {
		x0, y0 = math.Min(x0, p[0]), math.Min(y0, p[1])
		x1, y1 = math.Max(x1, p[0]), math.Max(y1, p[1])
	}
	r := &router{x0: math.Floor(x0), y0: math.Floor(y0), pads: map[int][]pad{}, names: []string{""}, chains: in.Chains, short: in.Short, drops: in.Drops}
	r.w, r.h = int((x1-r.x0)/grid)+2, int((y1-r.y0)/grid)+2
	n := r.w * r.h
	for l := range 2 {
		r.fixedTrack[l], r.usedTrack[l], r.histTrack[l] = make([]int32, n), make([]int16, n), make([]float32, n)
	}
	for l := range 2 {
		for d := range 4 {
			r.fixedStep[l][d] = make([]int32, n)
		}
	}
	r.fixedVia, r.usedVia, r.histVia = make([]int32, n), make([]int16, n), make([]float32, n)
	for i := range n {
		p := r.at(i)
		d := edgeDistance(p, in.Outline)
		in := inside(p, in.Outline)
		if !in || d < edgeGap+halfTrack-eps {
			r.fixedTrack[0][i], r.fixedTrack[1][i] = -1, -1
		}
		if !in || d < edgeGap+halfVia-eps {
			r.fixedVia[i] = -1
		}
		if in && d < edgeGap+halfTrack+2*grid {
			for k := range 4 {
				if segmentDistance(p, r.ahead(p, k), in0.Outline) < edgeGap+halfTrack-eps {
					r.fixedStep[0][k][i], r.fixedStep[1][k][i] = -1, -1
				}
			}
		}
	}
	for _, h := range in.Holes {
		c := []point{{h.X, h.Y}}
		track, vias := h.D/2+holeGap+halfTrack, h.D/2+holeGap+halfVia
		if h.Screw {
			track, vias = screwR+halfTrack, screwR+halfVia
		}
		r.around(c, vias+2*grid, func(i int, p point) {
			d := math.Hypot(p[0]-h.X, p[1]-h.Y)
			if d < track-eps {
				r.fixedTrack[0][i], r.fixedTrack[1][i] = -1, -1
			}
			for k := range 4 {
				if pointToSegment(c[0], p, r.ahead(p, k)) < track-eps {
					r.fixedStep[0][k][i], r.fixedStep[1][k][i] = -1, -1
				}
			}
			if d < vias-eps {
				r.fixedVia[i] = -1
			}
		})
	}
	for _, k := range in.Keepouts {
		r.around(k.Poly, 1, func(i int, p point) {
			d := distance(p, k.Poly)
			for _, l := range k.Layers {
				if d < halfTrack {
					r.fixedTrack[l][i] = -1
				}
				for step := range 4 {
					if segmentDistance(p, r.ahead(p, step), k.Poly) < halfTrack {
						r.fixedStep[l][step][i] = -1
					}
				}
			}
			if d < halfVia {
				r.fixedVia[i] = -1
			}
		})
	}
	for _, k := range in.NoVia {
		r.around(k, 1, func(i int, p point) {
			if distance(p, k) < halfVia {
				r.fixedVia[i] = -1
			}
		})
	}
	ids := map[string]int{}
	for n, p := range append(in.Pads, in.Metal...) {
		net := int32(-1)
		if p.Net != "" {
			if _, ok := ids[p.Net]; !ok {
				ids[p.Net] = len(r.names)
				r.names = append(r.names, p.Net)
			}
			net = int32(ids[p.Net])
			if n < len(in.Pads) {
				r.pads[ids[p.Net]] = append(r.pads[ids[p.Net]], p)
			}
		}
		r.around(p.Poly, 1, func(i int, q point) {
			d := distance(q, p.Poly)
			for _, l := range p.Layers {
				if d < clearance+halfTrack-eps {
					claim(&r.fixedTrack[l][i], net)
				}
				for k := range 4 {
					if segmentDistance(q, r.ahead(q, k), p.Poly) < clearance+halfTrack-eps {
						claim(&r.fixedStep[l][k][i], net)
					}
				}
			}
			if d < halfVia+0.1 {
				r.fixedVia[i] = -1
			} else if d < clearance+halfVia-eps {
				claim(&r.fixedVia[i], net)
			}
		})
	}
	return r
}

// route1 は 1 本のネットの経路である。node は layer*w*h + 格子番号とする。
type route1 struct {
	paths [][]int
}

type item struct {
	f    float64
	node int
}
type queue []item

func (q queue) Len() int           { return len(q) }
func (q queue) Less(i, j int) bool { return q[i].f < q[j].f }
func (q queue) Swap(i, j int)      { q[i], q[j] = q[j], q[i] }
func (q *queue) Push(x any)        { *q = append(*q, x.(item)) }
func (q *queue) Pop() any {
	o := *q
	x := o[len(o)-1]
	*q = o[:len(o)-1]
	return x
}

var steps = [8][2]int{{1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}, {0, -1}, {1, -1}}

type scratch struct {
	g      []float64
	from   []int32
	dir    []int8
	stamp  []int32
	target []int32
	run    int32
}

func (r *router) padNodes(p pad) []int {
	var out []int
	r.around(p.Poly, 0, func(i int, q point) {
		if inside(q, p.Poly) && edgeDistance(q, p.Poly) > 0.02 {
			for _, l := range p.Layers {
				out = append(out, l*r.w*r.h+i)
			}
		}
	})
	return out
}

func (r *router) connect(net int, pressure float64, s *scratch) (route1, bool) {
	n := r.w * r.h
	pads := r.pads[net]
	groups := make([][]int, len(pads))
	for i, p := range pads {
		groups[i] = r.padNodes(p)
		if len(groups[i]) == 0 {
			fmt.Fprintln(os.Stderr, "格子点の無い端子:", p.Ref, p.Num)
			return route1{}, false
		}
	}
	var out route1
	done := make([]bool, len(pads))
	// 順番の決まった端子は、前の端子から次の端子へ 1 本ずつ引く。枝分かれさせないため、前に引いた線には近づけない。
	var tree []int
	used := map[int]bool{}
	chain := r.chains[r.names[net]]
	for k, name := range chain {
		at := slices.IndexFunc(pads, func(p pad) bool { return p.Ref+"."+p.Num == name })
		if at < 0 {
			panic("順番に書いた端子が無い: " + name)
		}
		done[at] = true
		tree = append(tree, groups[at]...)
		if k == 0 {
			continue
		}
		before := slices.IndexFunc(pads, func(p pad) bool { return p.Ref+"."+p.Num == chain[k-1] })
		for _, v := range groups[before] {
			delete(used, v)
		}
		path, _ := r.search(int32(net), pressure, s, groups[before], map[int][]int{at: groups[at]}, used)
		if path == nil {
			return out, false
		}
		out.paths = append(out.paths, path)
		tree = append(tree, path...)
		for _, v := range path {
			for _, d := range trackTrack {
				if x, y := v%n%r.w+d[0], v%n/r.w+d[1]; x >= 0 && y >= 0 && x < r.w && y < r.h {
					used[v/n*n+y*r.w+x] = true
				}
			}
		}
	}
	for i, p := range pads {
		if len(p.Layers) > 1 || !slices.Contains(r.drops, p.Ref+"."+p.Num) {
			continue
		}
		// 反対の面で端子から dropReach 以内にある点を、行き先にする。
		var under []int
		r.around(p.Poly, dropReach, func(at int, q point) {
			if distance(q, p.Poly) < dropReach {
				under = append(under, (1-p.Layers[0])*r.w*r.h+at)
			}
		})
		path, _ := r.search(int32(net), pressure, s, groups[i], map[int][]int{i: under}, nil)
		if path == nil {
			return out, false
		}
		out.paths = append(out.paths, path)
		groups[i] = append(groups[i], path...)
	}
	if len(chain) == 0 {
		tree, done[0] = append(tree, groups[0]...), true
	}
	for {
		targets := map[int][]int{}
		for i, g := range groups {
			if !done[i] {
				targets[i] = g
			}
		}
		if len(targets) == 0 {
			return out, true
		}
		path, hit := r.search(int32(net), pressure, s, tree, targets, nil)
		if path == nil {
			return out, false
		}
		out.paths = append(out.paths, path)
		tree = append(append(tree, path...), groups[hit]...)
		done[hit] = true
	}
}

// search は、tree から targets のどれかまでの最短経路と、着いた端子の番号を返す。avoid の点は通らない。
func (r *router) search(id int32, pressure float64, s *scratch, tree []int, targets map[int][]int, avoid map[int]bool) ([]int, int) {
	n := r.w * r.h
	yield := 1.0
	if slices.Contains(r.short, r.names[id]) {
		yield = shortYield
	}
	pressure *= yield
	s.run++
	x0, y0, x1, y1 := r.w, r.h, 0, 0
	for i, g := range targets {
		for _, v := range g {
			s.target[v] = s.run*1000 + int32(i)
			x, y := v%n%r.w, v%n/r.w
			x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
		}
	}
	guess := func(v int) float64 {
		x, y := v%n%r.w, v%n/r.w
		dx, dy := float64(max(x0-x, x-x1, 0)), float64(max(y0-y, y-y1, 0))
		return math.Max(dx, dy) + (math.Sqrt2-1)*math.Min(dx, dy)
	}
	q := queue{}
	for _, v := range tree {
		s.stamp[v], s.g[v], s.from[v], s.dir[v] = s.run, 0, -1, -1
		q = append(q, item{guess(v), v})
	}
	heap.Init(&q)
	goal := -1
	for q.Len() > 0 {
		it := heap.Pop(&q).(item)
		v := it.node
		if it.f > s.g[v]+guess(v)+1e-9 {
			continue
		}
		if s.target[v]/1000 == s.run {
			goal = v
			break
		}
		l, i := v/n, v%n
		x, y := i%r.w, i/r.w
		push := func(to int, cost float64, d int8) {
			g := s.g[v] + cost
			if s.stamp[to] != s.run || g < s.g[to]-1e-9 {
				s.stamp[to], s.g[to], s.from[to], s.dir[to] = s.run, g, int32(v), d
				heap.Push(&q, item{g + guess(to), to})
			}
		}
		for d, st := range steps {
			nx, ny := x+st[0], y+st[1]
			if nx < 0 || ny < 0 || nx >= r.w || ny >= r.h {
				continue
			}
			j := ny*r.w + nx
			if o := r.fixedTrack[l][j]; o != 0 && o != id || avoid[l*n+j] {
				continue
			}
			// 逆向きの 1 歩は、行き先の点から見た 4 方向のどれかと同じ線である。
			from, k := i, d
			if d >= 4 {
				from, k = j, d-4
			}
			if o := r.fixedStep[l][k][from]; o != 0 && o != id {
				continue
			}
			length := 1.0
			if st[0] != 0 && st[1] != 0 {
				length = math.Sqrt2
			}
			// 表は縦、裏は横を優先すると、列と行が交差しやすくなる。
			if (l == 0 && st[1] == 0) || (l == 1 && st[0] == 0) {
				length *= 1.15
			}
			cost := length*(1+yield*float64(r.histTrack[l][j])) + pressure*float64(r.usedTrack[l][j])
			if s.dir[v] >= 0 && s.dir[v] != int8(d) {
				cost += turnCost
			}
			push(l*n+j, cost, int8(d))
		}
		if o := r.fixedVia[i]; (o == 0 || o == id) && !avoid[(1-l)*n+i] {
			if t := r.fixedTrack[1-l][i]; t == 0 || t == id {
				push((1-l)*n+i, viaCost*(1+yield*float64(r.histVia[i]))+pressure*4*float64(r.usedVia[i])+pressure*float64(r.usedTrack[1-l][i]), -1)
			}
		}
	}
	if goal < 0 {
		return nil, 0
	}
	var path []int
	for v := goal; v >= 0; v = int(s.from[v]) {
		path = append(path, v)
	}
	return path, int(s.target[goal] % 1000)
}

type footprint struct {
	track [2]map[int]bool
	via   map[int]bool
}

func disc(radius float64) [][2]int {
	var out [][2]int
	k := int(radius/grid) + 1
	for y := -k; y <= k; y++ {
		for x := -k; x <= k; x++ {
			if math.Hypot(float64(x), float64(y))*grid < radius-eps {
				out = append(out, [2]int{x, y})
			}
		}
	}
	return out
}

var (
	trackTrack = disc(2*halfTrack + clearance)
	trackVia   = disc(halfTrack + halfVia + clearance)
	viaVia     = disc(2*halfVia + clearance)
)

func (r *router) nodesOf(rt route1) (tracks [2]map[int]bool, vias map[int]bool) {
	n := r.w * r.h
	tracks = [2]map[int]bool{{}, {}}
	vias = map[int]bool{}
	for _, p := range rt.paths {
		for k, v := range p {
			tracks[v/n][v%n] = true
			if k > 0 && p[k-1]/n != v/n {
				vias[v%n] = true
			}
		}
	}
	return
}

func (r *router) blockedBy(rt route1) footprint {
	fp := footprint{[2]map[int]bool{{}, {}}, map[int]bool{}}
	spread := func(set map[int]bool, i int, shape [][2]int) {
		x, y := i%r.w, i/r.w
		for _, d := range shape {
			nx, ny := x+d[0], y+d[1]
			if nx >= 0 && ny >= 0 && nx < r.w && ny < r.h {
				set[ny*r.w+nx] = true
			}
		}
	}
	tracks, vias := r.nodesOf(rt)
	for l := range 2 {
		for i := range tracks[l] {
			spread(fp.track[l], i, trackTrack)
			spread(fp.via, i, trackVia)
		}
	}
	for i := range vias {
		spread(fp.track[0], i, trackVia)
		spread(fp.track[1], i, trackVia)
		spread(fp.via, i, viaVia)
	}
	return fp
}

func (r *router) apply(fp footprint, by int16) {
	for l := range 2 {
		for i := range fp.track[l] {
			r.usedTrack[l][i] += by
		}
	}
	for i := range fp.via {
		r.usedVia[i] += by
	}
}

// stitches は、表と裏の GND のベタをつなぐビアの位置を返す。
// 配線がベタを分断しても、反対の面を通ってつながるようにするため、約 stitchPitch ごとに置く。
func (r *router) stitches() []int {
	const stitchPitch = 10.0
	cell := int(stitchPitch / grid)
	var out []int
	for cy := cell / 2; cy < r.h; cy += cell {
		for cx := cell / 2; cx < r.w; cx += cell {
			best, distance := -1, math.Inf(1)
			for y := max(0, cy-cell/3); y <= min(r.h-1, cy+cell/3); y++ {
				for x := max(0, cx-cell/3); x <= min(r.w-1, cx+cell/3); x++ {
					i := y*r.w + x
					d := math.Hypot(float64(x-cx), float64(y-cy))
					if r.fixedVia[i] == 0 && r.usedVia[i] == 0 && d < distance {
						best, distance = i, d
					}
				}
			}
			if best >= 0 {
				out = append(out, best)
			}
		}
	}
	return out
}

// solve は、重なりが無くなるか limit 回になるまで全体を引き直す。
func solve(in input, limit, seed int) (r *router, order []int, routes map[int]route1, clean bool) {
	r = newRouter(in)
	n := r.w * r.h
	s := &scratch{g: make([]float64, 2*n), from: make([]int32, 2*n), dir: make([]int8, 2*n), stamp: make([]int32, 2*n), target: make([]int32, 2*n)}
	for id := range r.pads {
		if len(r.pads[id]) > 1 {
			order = append(order, id)
		}
	}
	size := func(id int) float64 {
		x0, y0, x1, y1 := math.Inf(1), math.Inf(1), math.Inf(-1), math.Inf(-1)
		for _, p := range r.pads[id] {
			x0, y0 = math.Min(x0, p.Poly[0][0]), math.Min(y0, p.Poly[0][1])
			x1, y1 = math.Max(x1, p.Poly[0][0]), math.Max(y1, p.Poly[0][1])
		}
		return x1 - x0 + y1 - y0
	}
	sort.Slice(order, func(a, b int) bool {
		if d := size(order[a]) - size(order[b]); d != 0 {
			return d < 0
		}
		return r.names[order[a]] < r.names[order[b]]
	})
	// 0 回目は短いネットから引く。2 回目からは、順番を混ぜて別の解を探す。
	if seed > 0 {
		rand.New(rand.NewPCG(uint64(seed), 0)).Shuffle(len(order), func(i, j int) { order[i], order[j] = order[j], order[i] })
	}
	routes = map[int]route1{}
	marks := map[int]footprint{}
	pressure := 1.0
	bad := map[int]bool{}
	for round := 0; round < limit && !clean; round++ {
		failed := map[int]bool{}
		for _, id := range order {
			if round > 0 && !bad[id] && round%5 != 0 {
				continue
			}
			if m, ok := marks[id]; ok {
				r.apply(m, -1)
			}
			rt, ok := r.connect(id, pressure, s)
			if !ok {
				failed[id] = true
				fmt.Fprintln(os.Stderr, "つながらない:", r.names[id])
			}
			routes[id], marks[id] = rt, r.blockedBy(rt)
			r.apply(marks[id], 1)
		}
		unreached := len(failed)
		conflicts := 0
		bad = failed
		for _, id := range order {
			tracks, vias := r.nodesOf(routes[id])
			for l := range 2 {
				for i := range tracks[l] {
					if r.usedTrack[l][i] > 1 {
						conflicts++
						bad[id] = true
						r.histTrack[l][i] += 0.6
					}
				}
			}
			for i := range vias {
				if r.usedVia[i] > 1 {
					conflicts++
					bad[id] = true
					r.histVia[i] += 0.6
				}
			}
		}
		fmt.Fprintf(os.Stderr, "%d 回目: 重なり %d、対象のネット %d、つながらないネット %d\n", round+1, conflicts, len(bad), unreached)
		clean = conflicts == 0 && unreached == 0
		pressure = math.Min(pressure*1.4, 400)
	}
	return r, order, routes, clean
}

func main() {
	inPath, outPath := flag.String("in", "", "入力の JSON"), flag.String("out", "", "出力の JSON")
	limit := flag.Int("limit", 60, "引き直す回数の上限")
	tries := flag.Int("tries", 1, "重なりが残ったときに、引く順番を変えてやり直す回数の上限")
	flag.Parse()
	raw, err := os.ReadFile(*inPath)
	if err != nil {
		panic(err)
	}
	var in input
	if err := json.Unmarshal(raw, &in); err != nil {
		panic(err)
	}
	var r *router
	var order []int
	var routes map[int]route1
	clean := false
	for seed := in.Seed; seed < in.Seed+*tries && !clean; seed++ {
		r, order, routes, clean = solve(in, *limit, seed)
	}
	n := r.w * r.h
	var out output
	for _, id := range order {
		_, vias := r.nodesOf(routes[id])
		for _, p := range routes[id].paths {
			start := 0
			for k := 1; k <= len(p); k++ {
				if k < len(p) && p[k]/n != p[k-1]/n {
					if k-1 > start {
						out.Segments = append(out.Segments, segment{r.names[id], p[start] / n, r.at(p[start] % n), r.at(p[k-1] % n)})
					}
					start = k
					continue
				}
				if k == len(p) || (k-start >= 1 && k-1 > start && p[k]-p[k-1] != p[k-1]-p[k-2]) {
					if k-1 > start {
						out.Segments = append(out.Segments, segment{r.names[id], p[start] / n, r.at(p[start] % n), r.at(p[k-1] % n)})
					}
					start = k - 1
				}
			}
		}
		for i := range vias {
			out.Vias = append(out.Vias, via{r.names[id], r.at(i)})
		}
	}
	for _, i := range r.stitches() {
		out.Vias = append(out.Vias, via{"GND", r.at(i)})
	}
	sort.Slice(out.Vias, func(a, b int) bool {
		p, q := out.Vias[a].At, out.Vias[b].At
		return p[0] < q[0] || p[0] == q[0] && p[1] < q[1]
	})
	b, _ := json.Marshal(out)
	if err := os.WriteFile(*outPath, b, 0o644); err != nil {
		panic(err)
	}
	if !clean {
		os.Exit(1)
	}
}
