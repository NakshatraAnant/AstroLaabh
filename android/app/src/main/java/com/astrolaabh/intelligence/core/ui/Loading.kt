package com.astrolaabh.intelligence.core.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.astrolaabh.intelligence.Parts
import com.astrolaabh.intelligence.core.net.Api
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Me
import com.astrolaabh.intelligence.core.net.Page
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

val LocalParts = staticCompositionLocalOf<Parts> { error("no parts") }
val LocalMe = staticCompositionLocalOf<Me> { error("not signed in") }
val LocalMessages = staticCompositionLocalOf<(String) -> Unit> { {} }

/** Loads what a screen shows, keeps it over rotation, and loads again after a change or while work is running. */
@Stable
abstract class Loading<T : Any>(protected val api: Api, private val pollWhile: (T) -> Boolean) : ViewModel() {
    var value by mutableStateOf<T?>(null)
        protected set
    var problem by mutableStateOf<Failure?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    private var seen = -1
    private var at = 0L
    private var latest = 0

    protected abstract suspend fun fetch(): T

    fun reload() { viewModelScope.launch { load() } }

    protected suspend fun load() {
        val mine = ++latest // attempts can overlap, for example when “Try again” is pressed twice. The last one counts
        busy = true
        val version = api.changes.value
        try {
            val new = fetch()
            if (mine != latest) return
            value = new
            problem = null
            seen = version
            at = System.nanoTime()
        } catch (e: Failure) {
            if (mine == latest) problem = e
        } finally {
            if (mine == latest) busy = false
        }
    }

    /** Runs only while the screen can be seen. */
    suspend fun watch(): Unit = api.changes.collectLatest { version ->
        if (version != seen || value == null || System.nanoTime() - at > 20_000_000_000L) load()
        while (value?.let(pollWhile) == true) {
            delay(2_500)
            load()
        }
    }
}

class One<T : Any>(api: Api, pollWhile: (T) -> Boolean, private val get: suspend (Api) -> T) : Loading<T>(api, pollWhile) {
    override suspend fun fetch(): T = get(api)
    fun put(new: T) { value = new }
}

/** A long list, loaded in pages. A row can move to the next page while somebody reads, so each [id] is kept only once. */
class Many<T : Any>(api: Api, private val id: (T) -> Any, pollWhile: (List<T>) -> Boolean, private val get: suspend (Api, Int) -> Page<T>) : Loading<List<T>>(api, pollWhile) {
    var total by mutableIntStateOf(0)
        private set
    var more by mutableStateOf(false)
        private set
    private var adding = false

    override suspend fun fetch(): List<T> {
        val wanted = value?.size ?: 1
        val found = mutableListOf<T>()
        do {
            val page = get(api, found.size)
            found += page.items
            total = page.total
            more = page.hasMore
        } while (page.hasMore && page.items.isNotEmpty() && found.size < wanted)
        return found.distinctBy(id)
    }

    fun next() {
        if (!more || adding || busy) return
        adding = true
        viewModelScope.launch {
            try {
                val page = get(api, value.orEmpty().size)
                value = (value.orEmpty() + page.items).distinctBy(id)
                more = page.hasMore
                total = page.total
            } catch (_: Failure) {
                more = false // pulling down loads the list again
            } finally {
                adding = false
            }
        }
    }
}

@Composable
private fun <T : Any> Watch(model: Loading<T>) {
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(model, owner) { owner.repeatOnLifecycle(Lifecycle.State.STARTED) { model.watch() } }
}

/** [key] must name everything [get] depends on. */
@Composable
fun <T : Any> one(key: String, pollWhile: (T) -> Boolean = { false }, get: suspend (Api) -> T): One<T> {
    val api = LocalParts.current.api
    val model = viewModel<One<T>>(key = key) { One(api, pollWhile, get) }
    Watch(model)
    return model
}

@Composable
fun <T : Any> many(key: String, id: (T) -> Any, pollWhile: (List<T>) -> Boolean = { false }, get: suspend (Api, Int) -> Page<T>): Many<T> {
    val api = LocalParts.current.api
    val model = viewModel<Many<T>>(key = key) { Many(api, id, pollWhile, get) }
    Watch(model)
    return model
}

/** Runs something the user asked for. It finishes even when the screen is left, and problems are always shown. */
@Stable
class Doing(private val scope: CoroutineScope, private val say: (String) -> Unit) {
    var busy by mutableStateOf(false)
        private set

    fun run(done: String? = null, failed: ((Failure) -> Boolean)? = null, action: suspend () -> Unit) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                action()
                done?.let(say)
            } catch (e: Failure) {
                if (failed?.invoke(e) != true) say(e.message)
            } finally {
                busy = false
            }
        }
    }
}

@Composable
fun doing(): Doing {
    val scope = LocalParts.current.scope
    val say = LocalMessages.current
    return remember { Doing(scope, say) }
}
