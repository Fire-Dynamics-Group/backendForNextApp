import math


def _xb(x1, x2, y1, y2, z1, z2):
    """Return XB string with each coordinate pair sorted min,max."""
    return f"{min(x1,x2)}, {max(x1,x2)}, {min(y1,y2)}, {max(y1,y2)},{min(z1,z2)}, {max(z1,z2)}"


def _landing_bbox(points):
    """Return (min_x, max_x, min_y, max_y) for a 2-point rect or N-point polygon."""
    xs = [p["x"] for p in points]
    ys = [p["y"] for p in points]
    return min(xs), max(xs), min(ys), max(ys)


def _decompose_landing_to_rects(points, angled_step=0.2):
    """Decompose a landing (2-pt rect or N-pt polygon) into axis-aligned (x1, x2, y1, y2) boxes.

    For 2-point rects returns a single box. For orthogonal polygons splits cleanly at
    vertex Y coordinates; angled edges subdivide at angled_step.
    """
    if len(points) <= 2:
        x1, x2, y1, y2 = _landing_bbox(points)
        return [(x1, x2, y1, y2)]

    poly = list(points)
    if len(poly) > 2 and abs(poly[0]["x"] - poly[-1]["x"]) < 1e-6 and abs(poly[0]["y"] - poly[-1]["y"]) < 1e-6:
        poly = poly[:-1]

    ys = sorted({round(p["y"], 4) for p in poly})
    y_bands = []
    for i in range(len(ys) - 1):
        ya, yb = ys[i], ys[i + 1]
        if yb - ya < 1e-5:
            continue
        has_angled = False
        for k in range(len(poly)):
            p1, p2 = poly[k], poly[(k + 1) % len(poly)]
            if abs(p1["x"] - p2["x"]) > 1e-5 and abs(p1["y"] - p2["y"]) > 1e-5:
                ey_min, ey_max = min(p1["y"], p2["y"]), max(p1["y"], p2["y"])
                if ey_min < yb - 1e-5 and ey_max > ya + 1e-5:
                    has_angled = True
                    break
        if has_angled and (yb - ya) > angled_step:
            n = max(1, int(math.ceil((yb - ya) / angled_step)))
            dy = (yb - ya) / n
            for s in range(n):
                y_bands.append((ya + s * dy, ya + (s + 1) * dy))
        else:
            y_bands.append((ya, yb))

    boxes = []
    for ya, yb in y_bands:
        y_mid = (ya + yb) / 2.0
        xs = []
        for k in range(len(poly)):
            p1, p2 = poly[k], poly[(k + 1) % len(poly)]
            y1, y2 = p1["y"], p2["y"]
            if (y1 <= y_mid < y2) or (y2 <= y_mid < y1):
                t = (y_mid - y1) / (y2 - y1)
                xs.append(p1["x"] + t * (p2["x"] - p1["x"]))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            if xs[k + 1] - xs[k] > 1e-5:
                boxes.append((xs[k], xs[k + 1], ya, yb))
    return boxes or [_landing_bbox(points)]


# TODO: add upper landings and stairs
def convert_points_to_dict(points):
    try:
        return [{"x": point.x, "y": point.y} for point in points]
    except:
        return points

def convert_canvas_points_to_fds(points, px_per_m):
    if __name__ != '__main__':
        points = convert_points_to_dict(points)
    # TODO: incorporate scale before sending co-ordinates
    points = [{"x": p["x"]/px_per_m, "y":p["y"]/px_per_m} for p in points]
    return points

# TODO: landings to be guaged from being closer to stair door; or be marked on drawing
def setup_landings(comments, fire_floor, total_floors, elements, px_per_m, z, stair_enclosure_roof_z, lowest_floor_landing_z=0, lowest_floor=0, landing_roles=None, landing_up_side=None, stair_style="overlapping"):
    array = []
    try:
        landings = [ f for f in elements if f.comments == comments]
        if landings:
            fire_floor_landing_points = landings[0].points
            fire_floor_halflanding_points = landings[-1].points
        else:
            # Handle the case where no elements match
            # For example, return an empty list or raise an exception
            print("no elements match")
            return []
    except:
        # landings = [ f for f in elements if f["comments"] == comments]
        filtered_elements = [f for f in elements if f["comments"] == comments]
        if filtered_elements:
            # output = filtered_elements[0]
            # points = output["points"]
            landings = filtered_elements
        else:
            # Handle the case where no elements match
            # For example, return an empty list or raise an exception
            print("no elements match")
            return []  
        # should be a check for 2 landings at frontend
        fire_floor_landing_points = landings[0]["points"]
        fire_floor_halflanding_points = landings[1]["points"]

    # Use explicit roles if provided, otherwise fall back to array order
    if landing_roles:
        floor_landing = next((l for l in landings if landing_roles.get(str(l.id if hasattr(l, 'id') else l.get('id', ''))) == 'floor'), None)
        half_landing = next((l for l in landings if landing_roles.get(str(l.id if hasattr(l, 'id') else l.get('id', ''))) == 'half'), None)
        if floor_landing and half_landing:
            try:
                fire_floor_landing_points = floor_landing.points
                fire_floor_halflanding_points = half_landing.points
            except:
                fire_floor_landing_points = floor_landing["points"]
                fire_floor_halflanding_points = half_landing["points"]

    # if __name__ != '__main__':
    # else:

    num_upper_landings = total_floors - fire_floor + 1 # perhaps need z of top floor? or add one on and use stair roof
    num_lower_landings = fire_floor - lowest_floor

    # convert to 4 corner points
    # # convert to fds coordinates
    # fire_floor_landing_points = convert_canvas_points_to_fds(fire_floor_landing_points, px_per_m)
    # fire_floor_halflanding_points = convert_canvas_points_to_fds(fire_floor_halflanding_points, px_per_m)
    z_list = []
    try:
        z_diff_lower = round((z - lowest_floor_landing_z) / num_lower_landings, 2)
    except:
        z_diff_lower = 0
    try:
        z_diff_higher = round((stair_enclosure_roof_z - z) / (num_upper_landings), 2)
    except:
        z_diff_higher = 0
    # lower z's
    lower_z = [lowest_floor_landing_z + (x * z_diff_lower) for x in range(num_lower_landings)]
    lower_z_halflanding = [round(x + 0.5 * z_diff_lower, 3) for x in lower_z]
    # upper z's
    upper_z = [z + (x * z_diff_higher) for x in range(num_upper_landings)] # includes top floor!
    upper_z_halflanding = [round(x + 0.5 * z_diff_higher, 3) for x in upper_z[:-1]]
    z_landing = lower_z + upper_z
    z_halflanding = lower_z_halflanding + upper_z_halflanding
    # LATER: allow for multiple stairs!!
    # landing_points = fire_floor_landing_points
    landing_x1, landing_x2, landing_y1, landing_y2 = _landing_bbox(fire_floor_landing_points)
    halflanding_x1, halflanding_x2, halflanding_y1, halflanding_y2 = _landing_bbox(fire_floor_halflanding_points)
    floor_landing_boxes = _decompose_landing_to_rects(fire_floor_landing_points)
    half_landing_boxes = _decompose_landing_to_rects(fire_floor_halflanding_points)
    # half_landing_points = fire_floor_landing_points[-1]
    ''' assume first rect is landing adn second is half landing 
        return fds lines
    '''
    num_steps = 8
    # Stair runs along the axis the two landings are offset on. Compare the
    # landings' bounding-box CENTRES, not single corners: the points come in as
    # two opposite corners whose ordering varies per drawing, so a corner-to-
    # corner delta can pick the wrong axis when the rectangles are offset
    # diagonally (e.g. 0406 North Finchley: x-offset stair misread as 'y').
    landing_cx = (landing_x1 + landing_x2) / 2
    landing_cy = (landing_y1 + landing_y2) / 2
    halflanding_cx = (halflanding_x1 + halflanding_x2) / 2
    halflanding_cy = (halflanding_y1 + halflanding_y2) / 2
    delta_x1 = abs(landing_cx - halflanding_cx)
    delta_y1 = abs(landing_cy - halflanding_cy)
    if delta_x1 > delta_y1:
        stair_direction = 'x'
        # Inner edges: the edges of each landing facing the gap between them
        fl_min_x = min(landing_x1, landing_x2)
        fl_max_x = max(landing_x1, landing_x2)
        hl_min_x = min(halflanding_x1, halflanding_x2)
        hl_max_x = max(halflanding_x1, halflanding_x2)
        if fl_max_x < hl_min_x:
            # FL is left, HL is right: FL inner = max, HL inner = min
            landing_inner_x = fl_max_x
            halflanding_inner_x = hl_min_x
        else:
            # HL is left, FL is right: HL inner = max, FL inner = min
            landing_inner_x = fl_min_x
            halflanding_inner_x = hl_max_x
        delta_interlandings = abs(landing_inner_x - halflanding_inner_x)
        # Use the overlap of both landings' y ranges so steps fit within both
        common_y1 = max(landing_y1, halflanding_y1)
        common_y2 = min(landing_y2, halflanding_y2)
        stair1_y1_list = [common_y1 for x in range(num_steps)]
        stair1_y2_list = [common_y2 for x in range(num_steps)]
        # find stair direction lists
        '''
            start at landing go to half landing
        '''
        # Determine stair direction: use landing_up_side if provided, else heuristic
        if landing_up_side == 'right':
            go_plus_x = True
        elif landing_up_side == 'left':
            go_plus_x = False
        else:
            go_plus_x = landing_x1 - halflanding_x2 < halflanding_x1 - landing_x2

        if stair_style == "individual":
            # Individual treads matching exe: both STEP1 and STEP2 use the same X range
            # spanning the gap between the two landings. STEP2 Z is reversed.
            # Direction determined by relative position, not landing_up_side.
            tread = math.ceil(100*(delta_interlandings / num_steps)) / 100
            # Steps fill the gap from the inner edge of one landing to the other
            gap_start_x = min(halflanding_inner_x, landing_inner_x)

            # STEP1: Z ascends with step_num. step 0 (low Z) near FL, step N (high Z) near HL.
            # STEP2: Z reversed. step 0 (high Z) near FL, step N (low Z) near HL.
            # Both flights: X runs from FL edge toward HL edge, so reversed Z
            # gives STEP2 high Z at FL end and low Z at HL end.
            if halflanding_inner_x < landing_inner_x:
                # HL is left, FL is right: X decreases from FL toward HL
                stair_x1_list = [landing_inner_x - tread*(x+1) for x in range(num_steps)]
                stair_x2_list = [landing_inner_x - tread*x for x in range(num_steps)]
            else:
                # HL is right, FL is left: X increases from FL toward HL
                stair_x1_list = [landing_inner_x + tread*x for x in range(num_steps)]
                stair_x2_list = [landing_inner_x + tread*(x+1) for x in range(num_steps)]
            # STEP2: same X direction (FL toward HL) so reversed Z gives
            # high Z at FL end, low Z at HL end
            stair2_x1_list = list(stair_x1_list)
            stair2_x2_list = list(stair_x2_list)
        else:
            # Overlapping style: top step (step 7) overlaps the destination landing,
            # bottom step (step 0) just protrudes from the source landing.
            tread = math.ceil(100*(delta_interlandings / (num_steps - 1))) / 100
            if go_plus_x:
                # STEP1: top step (7) at half landing, bottom step (0) near floor landing
                stair_x1_list = [halflanding_x1 - tread*(num_steps-1-x) for x in range(num_steps)]
                stair_x2_list = [halflanding_x2 - tread*(num_steps-1-x) for x in range(num_steps)]
                # STEP2: top step (7) at floor landing, bottom step (0) near half landing
                stair2_x1_list = [landing_x1 + tread*(num_steps-1-x) for x in range(num_steps)]
                stair2_x2_list = [landing_x2 + tread*(num_steps-1-x) for x in range(num_steps)]
            else:
                # STEP1: top step at half landing, bottom step near floor landing
                stair_x1_list = [halflanding_x1 + tread*(num_steps-1-x) for x in range(num_steps)]
                stair_x2_list = [halflanding_x2 + tread*(num_steps-1-x) for x in range(num_steps)]
                # STEP2: top step at floor landing, bottom step near half landing
                stair2_x1_list = [landing_x1 - tread*(num_steps-1-x) for x in range(num_steps)]
                stair2_x2_list = [landing_x2 - tread*(num_steps-1-x) for x in range(num_steps)]

        stair_y_mid_list = [common_y1 + (common_y2 - common_y1)/2 for x in range(num_steps)]
        stair_1_y2_list = stair_y_mid_list
        stair_2_y1_list = stair_y_mid_list
    else:
        stair_direction = 'y'
        # Inner edges: the edges of each landing facing the gap
        fl_min_y = min(landing_y1, landing_y2)
        fl_max_y = max(landing_y1, landing_y2)
        hl_min_y = min(halflanding_y1, halflanding_y2)
        hl_max_y = max(halflanding_y1, halflanding_y2)
        if fl_max_y < hl_min_y:
            landing_inner_y = fl_max_y
            halflanding_inner_y = hl_min_y
        else:
            landing_inner_y = fl_min_y
            halflanding_inner_y = hl_max_y
        delta_interlandings = abs(landing_inner_y - halflanding_inner_y)
        # Use the overlap of both landings' x ranges so steps fit within both
        common_x1 = max(landing_x1, halflanding_x1)
        common_x2 = min(landing_x2, halflanding_x2)
        stair_x1_list = [common_x1 for x in range(num_steps)]
        stair_x2_list = [common_x2 for x in range(num_steps)]
        stair_x_mid_list = [common_x1 + (common_x2 - common_x1)/2 for x in range(num_steps)]
        stair_1_x2_list = stair_x_mid_list
        stair_2_x1_list = stair_x_mid_list

        # Climb direction: landing_up_side if given, else derive from the landings'
        # INNER edges (robust to rectangle point ordering). The old raw
        # landing_y1/landing_y2 heuristic + source-anchored marching mis-placed the
        # flight so it never reached the destination landing — see
        # test_stairs_dev_db.py (Sam's Big Residential, Kirsty's House).
        if landing_up_side == 'bottom':
            go_plus_y = True
        elif landing_up_side == 'top':
            go_plus_y = False
        else:
            go_plus_y = halflanding_inner_y > landing_inner_y

        if stair_style == "individual":
            # Individual treads: both flights share one Y range that fills the gap
            # from the floor-landing inner edge toward the half landing.
            tread = math.ceil(100*(delta_interlandings / num_steps)) / 100
            if halflanding_inner_y < landing_inner_y:
                stair1_y1_list = [landing_inner_y - tread*(x+1) for x in range(num_steps)]
                stair1_y2_list = [landing_inner_y - tread*x for x in range(num_steps)]
            else:
                stair1_y1_list = [landing_inner_y + tread*x for x in range(num_steps)]
                stair1_y2_list = [landing_inner_y + tread*(x+1) for x in range(num_steps)]
            stair2_y1_list = list(stair1_y1_list)
            stair2_y2_list = list(stair1_y2_list)
        else:
            # Overlapping style — mirror of the x branch: the TOP step (num_steps-1)
            # sits on the destination landing's full extent and the flight marches
            # back one tread per step toward the source. So the flight always
            # bridges BOTH landings regardless of point order.
            tread = math.ceil(100*(delta_interlandings / (num_steps - 1))) / 100
            if go_plus_y:
                # STEP1: top step on half landing, bottom step toward floor landing
                stair1_y1_list = [halflanding_y1 - tread*(num_steps-1-x) for x in range(num_steps)]
                stair1_y2_list = [halflanding_y2 - tread*(num_steps-1-x) for x in range(num_steps)]
                # STEP2: top step on next floor landing, bottom step toward half landing
                stair2_y1_list = [landing_y1 + tread*(num_steps-1-x) for x in range(num_steps)]
                stair2_y2_list = [landing_y2 + tread*(num_steps-1-x) for x in range(num_steps)]
            else:
                stair1_y1_list = [halflanding_y1 + tread*(num_steps-1-x) for x in range(num_steps)]
                stair1_y2_list = [halflanding_y2 + tread*(num_steps-1-x) for x in range(num_steps)]
                stair2_y1_list = [landing_y1 - tread*(num_steps-1-x) for x in range(num_steps)]
                stair2_y2_list = [landing_y2 - tread*(num_steps-1-x) for x in range(num_steps)]

    # tread = math.ceil(100*(delta_interlandings / 8)) / 100 # diff between landings / 8
    # steps should be halfway of landing expanse i.e. to middle of the landing to the outerside
    step_array = []
    for idx, z_current in enumerate(z_landing):
        for lx1, lx2, ly1, ly2 in floor_landing_boxes:
            output = f"&OBST ID='LANDING', XB = {_xb(round(lx1, 3), round(lx2, 3), round(ly1, 3), round(ly2, 3), round(z_current - 0.2, 3), round(z_current, 3))}, SURF_ID = 'Plasterboard'/"
            array.append(output)


        # loop through landing to half landing
        # # should 
        if idx < len(z_halflanding):
            # Both interfacing steps overlap their landings with matching max z:
            # step 0 z2 = z_current (source landing), step N-1 z2 = z_dest (destination landing)
            height_per_step = (z_halflanding[idx] - z_current) / (num_steps - 1)
            for step_num in range(num_steps):
                current_step_z1 = round(z_current + ((step_num - 1) * height_per_step), 3)
                current_step_z2 = round(z_current + (step_num * height_per_step), 3)
                # Clamp: bottom step z2 <= source landing z, top step z2 <= dest landing z
                if step_num == 0:
                    current_step_z2 = min(current_step_z2, round(z_current, 3))
                if step_num == num_steps - 1:
                    current_step_z2 = min(current_step_z2, round(z_halflanding[idx], 3))
                if stair_direction == 'x':
                    s1_x1 = round(stair_x1_list[step_num], 3)
                    s1_x2 = round(stair_x2_list[step_num], 3)
                    s1_y1 = round(stair1_y1_list[step_num], 3)
                    s1_y2 = round(stair_1_y2_list[step_num], 3)
                    # Extend bottom step into source landing
                    if step_num == 0:
                        if go_plus_x:
                            s1_x1 = round(landing_x1, 3)
                        else:
                            s1_x2 = round(landing_x2, 3)
                else:
                    s1_x1 = round(stair_x1_list[step_num], 3)
                    s1_x2 = round(stair_1_x2_list[step_num], 3)
                    s1_y1 = round(stair1_y1_list[step_num], 3)
                    s1_y2 = round(stair1_y2_list[step_num], 3)
                    # Extend bottom step onto the source (floor) landing. Use the
                    # landing's outer edge so it reaches regardless of point order.
                    if step_num == 0:
                        if go_plus_y:
                            s1_y1 = round(fl_min_y, 3)
                        else:
                            s1_y2 = round(fl_max_y, 3)
                current_step_line = f"&OBST ID='STEP1', XB = {_xb(s1_x1, s1_x2, s1_y1, s1_y2, current_step_z1, current_step_z2)}, SURF_ID = 'Plasterboard'/"
                array.append(current_step_line)
    for idx, z_current in enumerate(z_halflanding):
        for hx1, hx2, hy1, hy2 in half_landing_boxes:
            output = f"&OBST ID='HALFLANDING', XB = {_xb(round(hx1, 3), round(hx2, 3), round(hy1, 3), round(hy2, 3), round(z_current - 0.2, 3), round(z_current, 3))}, SURF_ID = 'Plasterboard'/"
            array.append(output)

        if idx < len(z_halflanding):
            z_dest = z_landing[idx+1]
            height_per_step = (z_dest - z_current) / (num_steps - 1)

            if stair_style == "individual":
                # Exe reverses Z for STEP2: step 0 (spatially near half landing)
                # gets the highest Z, step N-1 (near next floor landing) gets lowest.
                # Pre-compute reversed Z pairs.
                step2_z_pairs = []
                for sn in range(num_steps):
                    sz1 = round(z_current + ((sn - 1) * height_per_step), 3)
                    sz2 = round(z_current + (sn * height_per_step), 3)
                    if sn == 0:
                        sz2 = min(sz2, round(z_current, 3))
                    if sn == num_steps - 1:
                        sz2 = min(sz2, round(z_dest, 3))
                    step2_z_pairs.append((sz1, sz2))
                step2_z_pairs.reverse()

                for step_num in range(num_steps):
                    sz1, sz2 = step2_z_pairs[step_num]
                    if stair_direction == 'x':
                        s2_x1 = round(stair2_x1_list[step_num], 3)
                        s2_x2 = round(stair2_x2_list[step_num], 3)
                        s2_y1 = round(stair_2_y1_list[step_num], 3)
                        s2_y2 = round(stair1_y2_list[step_num], 3)
                    else:
                        s2_x1 = round(stair_2_x1_list[step_num], 3)
                        s2_x2 = round(stair_x2_list[step_num], 3)
                        s2_y1 = round(stair2_y1_list[step_num], 3)
                        s2_y2 = round(stair2_y2_list[step_num], 3)
                    current_step_line = f"&OBST ID='STEP2', XB = {_xb(s2_x1, s2_x2, s2_y1, s2_y2, sz1, sz2)}, SURF_ID = 'Plasterboard'/"
                    array.append(current_step_line)
            else:
                # Overlapping style: Z ascends as step_num increases (same as STEP1)
                for step_num in range(num_steps):
                    current_step_z1 = round(z_current + ((step_num - 1) * height_per_step), 3)
                    current_step_z2 = round(z_current + (step_num * height_per_step), 3)
                    if step_num == 0:
                        current_step_z2 = min(current_step_z2, round(z_current, 3))
                    if step_num == num_steps - 1:
                        current_step_z2 = min(current_step_z2, round(z_dest, 3))
                    if stair_direction == 'x':
                        s2_x1 = round(stair2_x1_list[step_num], 3)
                        s2_x2 = round(stair2_x2_list[step_num], 3)
                        s2_y1 = round(stair_2_y1_list[step_num], 3)
                        s2_y2 = round(stair1_y2_list[step_num], 3)
                        if step_num == 0:
                            if go_plus_x:
                                s2_x2 = round(halflanding_x2, 3)
                            else:
                                s2_x1 = round(halflanding_x1, 3)
                    else:
                        s2_x1 = round(stair_2_x1_list[step_num], 3)
                        s2_x2 = round(stair_x2_list[step_num], 3)
                        s2_y1 = round(stair2_y1_list[step_num], 3)
                        s2_y2 = round(stair2_y2_list[step_num], 3)
                        # Bottom step overlaps the full source half landing,
                        # mirroring STEP1's bottom step which spans the full source
                        # floor landing. The per-step list already pins one edge to
                        # a half-landing boundary, so setting only the other edge
                        # (the old code) collapsed step 0 to zero depth — set both
                        # edges to the half-landing extents instead.
                        if step_num == 0:
                            s2_y1 = round(halflanding_y1, 3)
                            s2_y2 = round(halflanding_y2, 3)
                    current_step_line = f"&OBST ID='STEP2', XB = {_xb(s2_x1, s2_x2, s2_y1, s2_y2, round(current_step_z1, 3), round(current_step_z2, 3))}, SURF_ID = 'Plasterboard'/"
                    array.append(current_step_line)
    # also half landing
    # 
    # assume 8 steps between 
    # start at landing; find if pos or negative to half landing
    # step in tread distance; step_heihgt
    '''
    step height depends on height between landing and next half landing etc
    add to fds file
    '''

    return array
    pass

def create_landings_fds_lines():
    pass

if __name__ == '__main__':     
    px_per_m = 33.600380950221385
    from mockData import stairElsTwo
    # setup_landings(
    #                 comments="landing", 
    #                 fire_floor=4, 
    #                 total_floors=7, 
    #                 elements=stairElsTwo, 
    #                 px_per_m=px_per_m,
    #                 z=25, 
    #                 stair_enclosure_roof_z=60
    #                 )
    
    '''
    elementList=[Element(comments='stairObstruction', id=0, points=[Point(x=609.0521531954386, y=915.2423067144568), Point(x=665.630768519605, y=915.2423067144568), Point(x=665.630768519605, y=895.2733836588687), Point(x=695.5841531029872, y=895.2733836588687), Point(x=695.5841531029872, y=1094.9626142147501), Point(x=609.0521531954386, y=1094.9626142147501), Point(x=609.0521531954386, y=915.2423067144568)], type='polyline')] 
    z=3.0 
    wall_height=3.0 
    wall_thickness=0.2 
    stair_height=20.0 
    px_per_m=33.6 
    fire_floor=1 
    total_floors=8 
    stair_enclosure_roof_z=25.0
    '''
    setup_landings(
                    comments="landing", 
                    fire_floor=3, 
                    total_floors=6, 
                    elements=stairElsTwo,
                    # elements=[{"comments":"landing","points":[{"x":609.0521531954386,"y":915.2423067144568},{"x":665.630768519605,"y":915.2423067144568},{"x":665.630768519605,"y":895.2733836588687},{"x":695.5841531029872,"y":895.2733836588687},{"x":695.5841531029872,"y":1094.9626142147501},{"x":609.0521531954386,"y":1094.9626142147501},{"x":609.0521531954386,"y":915.2423067144568}],"type":"polyline"}], 
                    px_per_m=33.6,
                    z=10, 
                    stair_enclosure_roof_z=35.0 
    )
