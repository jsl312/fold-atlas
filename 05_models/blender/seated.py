"""Seat a RenderPeople rigged scan (12-07): import the FBX, pose it sitting on a seat of a given height, place it.

The free rigged scans (Carla, Claudia, Eric) share one skeleton: centimetres, Z up, facing -Y, A-pose. Bone roll
axes are irregular, so every pose step is done in armature space: a bone's world rotation is set to
(rotation mapping its rest direction onto a wanted direction) @ (its rest rotation), and children follow.
"""
import math
import os
import bpy
from mathutils import Matrix, Vector

TWIST = float(os.environ.get("FA_SEAT_TWIST", "0"))       # forearm roll (palms down), tuned on test renders
RIG_DIR =os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "people_rigged")


def _dir(v):
    return Vector(v).normalized()


LIMB = {"upperleg": "lowerleg", "lowerleg": "foot", "upperarm": "lowerarm", "lowerarm": "hand"}


def _aim(arm, name, want, extra=None):
    """Turn bone `name` so the limb (its head -> the next joint's head, rest pose) points along `want`
    (armature space), keeping its head. The bones' own Y axes do not follow the limbs in these rigs."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[name]
    rest = arm.data.bones[name].matrix_local
    base, side = name.rsplit("_", 1)
    rd = (arm.data.bones[LIMB[base] + "_" + side].head_local - arm.data.bones[name].head_local).normalized()
    q = rd.rotation_difference(_dir(want))
    R = q.to_matrix()
    if extra is not None:                                  # an extra twist about the new direction (degrees)
        R = Matrix.Rotation(math.radians(extra), 3, _dir(want)) @ R
    head = pb.matrix.translation.copy()
    M = (R @ rest.to_3x3()).to_4x4()
    M.translation = head
    pb.matrix = M


def _turn(arm, name, R):
    """Set bone `name` to world rotation R @ rest (R a 3x3 in armature space), keeping its head."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[name]
    rest = arm.data.bones[name].matrix_local
    head = pb.matrix.translation.copy()
    M = (R @ rest.to_3x3()).to_4x4()
    M.translation = head
    pb.matrix = M


def standing(key, x, y, face, upper=(0.15, -0.55, -0.82), fore=(-0.1, -0.85, -0.1), lean=20.0, head_down=15.0,
             head_turn=0.0, coll=None, knees=0.0, target=None):
    """Import rp_<key>_rigged_* standing on the floor at (x, y) facing `face` (0 = -y), the back bent forward by
    `lean`, both arms aimed (armature space, left arm; the right is mirrored). knees: degrees the knees bend (the
    hips drop, feet stay flat on the floor). target (x, y, z): solve the lean so the wrists' midpoint reaches z and
    move the body so it lands on (x, y); the given x, y are then ignored."""
    sub = next(d for d in os.listdir(RIG_DIR) if d.startswith("rp_" + key))
    path = os.path.join(RIG_DIR, sub, sub + "_zup_a.fbx")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    geo = [o for o in new if o.type == "MESH"]
    for m in {s.material for o in geo for s in o.material_slots if s.material}:
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Roughness"].default_value = 0.75
            bsdf.inputs["Specular IOR Level"].default_value = 0.35
    if coll is not None:
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
    bpy.context.view_layer.update()
    foot0 = arm.data.bones["foot_l"].head_local.z

    def pose(lean_):
        if knees:                                          # thighs forward, shins back by the same angle: feet stay under
            k_ = math.radians(knees)
            for s_ in ("l", "r"):
                sx = 1 if s_ == "l" else -1
                _aim(arm, "upperleg_" + s_, (sx * 0.08, -math.sin(k_), -math.cos(k_)))
                _aim(arm, "lowerleg_" + s_, (sx * 0.03, math.sin(k_), -math.cos(k_)))
                _turn(arm, "foot_" + s_, Matrix.Identity(3))
        for i, b in enumerate(("spine_01", "spine_02", "spine_03")):
            _turn(arm, b, Matrix.Rotation(math.radians(lean_ * (i + 1) / 3), 3, "X"))
        _turn(arm, "neck", Matrix.Rotation(math.radians(lean_ + head_down * 0.4), 3, "X"))
        _turn(arm, "head", Matrix.Rotation(math.radians(head_turn), 3, "Z") @ Matrix.Rotation(math.radians(lean_ + head_down), 3, "X"))
        for s_ in ("l", "r"):
            sx = 1 if s_ == "l" else -1
            _aim(arm, "upperarm_" + s_, (sx * upper[0], upper[1], upper[2]))
            _aim(arm, "lowerarm_" + s_, (sx * fore[0], fore[1], fore[2]), extra=TWIST * sx)
        bpy.context.view_layer.update()
        drop = (min(arm.pose.bones["foot_l"].head.z, arm.pose.bones["foot_r"].head.z) - foot0) * 0.01   # m the feet rose
        hand = (arm.pose.bones["hand_l"].head + arm.pose.bones["hand_r"].head) * 0.005                   # wrists' mid, m
        return drop, hand

    if target is None:
        drop, hand = pose(lean)
        loc = Vector((x, y, -drop))
    else:
        best = None
        for l_ in range(0, 80, 4):                         # the lean that brings the wrists closest to the target height
            drop, hand = pose(l_)
            err = abs(hand.z - drop - target[2])
            if best is None or err < best[0]:
                best = (err, l_)
        drop, hand = pose(best[1])
        hw = Matrix.Rotation(math.radians(face), 3, "Z") @ Vector((hand.x, hand.y, 0.0))
        loc = Vector((target[0] - hw.x, target[1] - hw.y, -drop))
        print("standing %s: lean %d, wrists %.3f (target %.3f)" % (key, best[1], hand.z - drop, target[2]))
    arm.matrix_world = (Matrix.Translation(loc) @ Matrix.Rotation(math.radians(face), 4, "Z") @ Matrix.Scale(0.01, 4))
    return arm, geo


def seated(key, x, y, face, seat=0.45, lean=12.0, head_down=18.0, head_turn=0.0, reach=(0.0, 0.0),
           knees=(0.0, 0.0), arms="table", coll=None):
    """Import rp_<key>_rigged_* and sit it with the hip joint over (x, y) facing `face` degrees (0 = -y)."""
    sub = next(d for d in os.listdir(RIG_DIR) if d.startswith("rp_" + key))
    path = os.path.join(RIG_DIR, sub, sub + "_zup_a.fbx")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    geo = [o for o in new if o.type == "MESH"]
    for m in {s.material for o in geo for s in o.material_slots if s.material}:
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Roughness"].default_value = 0.75
            bsdf.inputs["Specular IOR Level"].default_value = 0.35
    if coll is not None:
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
    bpy.context.view_layer.update()

    # legs: thighs forward (a little apart), shins down, feet flat
    for s_, k_ in (("l", knees[0]), ("r", knees[1])):
        sx = 1 if s_ == "l" else -1
        _aim(arm, "upperleg_" + s_, (sx * 0.12 + k_, -1.0, -0.05))
        _turn(arm, "lowerleg_" + s_, Matrix.Rotation(math.radians(sx * 4), 3, "Z"))
        _turn(arm, "foot_" + s_, Matrix.Rotation(math.radians(sx * 8), 3, "Z"))
    # torso: lean toward the table, head down to the work
    for i, b in enumerate(("spine_01", "spine_02", "spine_03")):
        _turn(arm, b, Matrix.Rotation(math.radians(lean * (i + 1) / 3), 3, "X"))
    _turn(arm, "neck", Matrix.Rotation(math.radians(lean + head_down * 0.4), 3, "X"))
    _turn(arm, "head", Matrix.Rotation(math.radians(head_turn), 3, "Z") @ Matrix.Rotation(math.radians(lean + head_down), 3, "X"))
    # arms: upper arms down by the body, forearms forward onto the table, hands in front
    for s_, (rx) in (("l", reach[0]), ("r", reach[1])):
        sx = 1 if s_ == "l" else -1
        if arms == "table":
            _aim(arm, "upperarm_" + s_, (sx * 0.18, -0.38, -0.9))
            _aim(arm, "lowerarm_" + s_, (-sx * 0.32 + rx, -0.94, -0.08), extra=TWIST * sx)
        else:                                              # resting on the thighs
            _aim(arm, "upperarm_" + s_, (sx * 0.15, -0.2, -0.97))
            _aim(arm, "lowerarm_" + s_, (-sx * 0.2, -0.95, -0.25), extra=TWIST * sx)
    bpy.context.view_layer.update()

    # place: the hip joint (rest 0.969 m) at seat + 0.095, turned to `face`
    hip = arm.data.bones["hip"].head_local * 0.01
    arm.matrix_world = (Matrix.Translation((x, y, seat + 0.095)) @ Matrix.Rotation(math.radians(face), 4, "Z")
                        @ Matrix.Translation(-Vector((hip.x, hip.y, hip.z))) @ Matrix.Scale(0.01, 4))
    return arm, geo
